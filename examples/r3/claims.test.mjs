import { strict as assert } from 'node:assert';
import { createPublicKey, verify } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { assess, fixture } from './claims.mjs';

const original = fixture('evidence');
const controls = fixture('alternatives');
const expected = { decision: 'allow', read: 'observed', history: 'complete' };
const publicKeys = fixture('trust').publicKeys;

function signatureAlone(who, item) {
  const key = createPublicKey({ key: Buffer.from(publicKeys[who], 'base64'), format: 'der', type: 'spki' });
  return verify(null, Buffer.from(JSON.stringify(item.payload)), key, Buffer.from(item.signature, 'base64'));
}

test('all four records support the positive case', () => {
  assert.deepEqual(assess(original), expected);
});

test('all 16 subsets of the four sources give claim-specific answers', () => {
  for (let subset = 0; subset < 16; subset++) {
    const copy = structuredClone(original);
    ['decision', 'effect', 'first', 'second'].forEach((key, i) => {
      if (subset & (1 << i)) delete copy[key];
    });
    assert.deepEqual(assess(copy), {
      decision: subset & 1 ? 'unknown' : 'allow',
      read: subset & 2 ? 'unknown' : 'observed',
      history: subset & 12 ? 'incomplete' : 'complete',
    }, 'removal mask ' + subset);
  }
});

test('a genuine backend statement about a second attempt cannot fill the gap', () => {
  assert.ok(signatureAlone('backend', controls.otherRead));
  const restored = controls.otherRead.payload.with(2, original.effect.payload[2]);
  assert.deepEqual(restored, original.effect.payload);
  assert.notEqual(controls.otherRead.payload[2], original.effect.payload[2]);
  assert.deepEqual(assess({ ...original, effect: controls.otherRead }), { ...expected, read: 'refused' });
});

test('a genuine receipt with the wrong parent breaks the chain', () => {
  assert.ok(signatureAlone('planner', controls.wrongParent));
  assert.notEqual(controls.wrongParent.payload.at(-1), original.second.payload.at(-1));
  const restored = controls.wrongParent.payload.with(-1, original.second.payload.at(-1));
  assert.deepEqual(restored, original.second.payload);
  assert.deepEqual(assess({ ...original, second: controls.wrongParent }), { ...expected, history: 'refused' });
});

test('every field and signature is checked', () => {
  for (const [key, claim] of Object.entries({
    first: 'history', second: 'history', decision: 'decision', effect: 'read'
  })) {
    const wanted = { ...expected, [claim]: 'refused' };
    for (const i of original[key].payload.keys()) {
      const copy = structuredClone(original);
      copy[key].payload[i] += '-changed';
      assert.deepEqual(assess(copy), wanted);
    }
    const copy = structuredClone(original);
    const bytes = Buffer.from(copy[key].signature, 'base64');
    bytes[0] ^= 1;
    copy[key].signature = bytes.toString('base64');
    assert.deepEqual(assess(copy), wanted);
    for (const invalid of [null, {}, false, { ...original[key], signature: 'invalid' }]) {
      assert.deepEqual(assess({ ...original, [key]: invalid }), wanted);
    }
  }
});

test('misplaced receipts and signatures fail independently', () => {
  assert.deepEqual(assess({ ...original, first: original.second, second: original.first }),
                   { ...expected, history: 'refused' });
  const copy = structuredClone(original);
  copy.decision.signature = copy.effect.signature;
  assert.deepEqual(assess(copy), { ...expected, decision: 'refused' });
});

test('malformed containers cannot produce a passing result', () => {
  for (const record of [null, false, [], 'allow']) assert.throws(() => assess(record), TypeError);
});

test('the command distinguishes incomplete, refused and malformed inputs', t => {
  const dir = mkdtempSync(join(tmpdir(), 'r3-test-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const script = fileURLToPath(new URL('./check.mjs', import.meta.url));
  const file = join(dir, 'trial.json');
  function run(input, status) {
    writeFileSync(file, input);
    const result = spawnSync(process.execPath, [script, file], { encoding: 'utf8' });
    assert.equal(result.status, status, result.stderr);
    return result.stdout;
  }

  assert.deepEqual(JSON.parse(run(JSON.stringify(original), 0)), expected);
  const missing = { ...original, effect: undefined };
  assert.deepEqual(JSON.parse(run(JSON.stringify(missing), 1)), { ...expected, read: 'unknown' });
  const conflict = { ...missing, second: controls.wrongParent };
  assert.deepEqual(JSON.parse(run(JSON.stringify(conflict), 2)),
                   { ...expected, read: 'unknown', history: 'refused' });
  assert.equal(run('{', 2), '');
});
