// Synthetic R3 fixture. Trust comes from a separate file, never from a submitted record.
import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';

export const fixture = name =>
  JSON.parse(readFileSync(new URL(name + '.json', import.meta.url), 'utf8'));

const trusted = fixture('trust');
const keys = Object.fromEntries(Object.entries(trusted.publicKeys).map(([who, data]) => [
  who, createPublicKey({ key: Buffer.from(data, 'base64'), format: 'der', type: 'spki' })
]));
const encode = fields => Buffer.from(JSON.stringify(fields), 'utf8');
const digest = fields => createHash('sha256').update(encode(fields)).digest('hex');
const context = ['demo/v1', trusted.task, trusted.attempt, digest(trusted.args), digest(trusted.policy)];

function authentic(record, signer, suffix) {
  if (!record || typeof record.signature !== 'string' || !Array.isArray(record.payload)) {
    return false;
  }
  const payload = encode(record.payload);
  const signature = Buffer.from(record.signature, 'base64');
  return signature.length === 64 && signature.toString('base64') === record.signature &&
    payload.equals(encode([...context, ...suffix])) && verify(null, payload, keys[signer], signature);
}

function claim(record, who, fields, success) {
  if (record === undefined) return 'unknown';
  return authentic(record, who, fields) ? success : 'refused';
}

function history(first, second) {
  if (first === undefined || second === undefined) return 'incomplete';
  if (!authentic(first, 'origin', ['handoff', 'origin', 'planner', 'root'])) return 'refused';
  const parent = digest([first.payload, first.signature]);
  return authentic(second, 'planner', ['handoff', 'planner', 'worker', parent])
    ? 'complete' : 'refused';
}

// Each row describes the evidence that remains for a single expected operation.
// A refusal concerns the evidence, not the gateway's permission decision.
export function assess(record) {
  if (!record || typeof record !== 'object' || Array.isArray(record)) {
    throw new TypeError('Expected an object with the retained evidence fields');
  }
  return {
    decision: claim(record.decision, 'gateway', ['decision', 'worker', 'allow'], 'allow'),
    read: claim(record.effect, 'backend', ['read', 'worker', 'success', 'demo-object-7'], 'observed'),
    history: history(record.first, record.second),
  };
}
