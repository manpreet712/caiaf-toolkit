import { readFileSync } from 'node:fs';
import { assess, fixture } from './claims.mjs';

function demo() {
  const original = fixture('evidence');
  const { otherRead, wrongParent } = fixture('alternatives');
  const scenarios = [
    ['intact', original],
    ['remove planner receipt', { ...original, second: undefined }],
    ['remove backend record', { ...original, effect: undefined }],
    ['remove decision', { ...original, decision: undefined }],
    ['different attempt', { ...original, effect: otherRead }],
    ['wrong parent', { ...original, second: wrongParent }],
  ];
  console.log('Evidence                 Decision   Read       History');
  for (const [name, record] of scenarios) {
    const result = assess(record);
    console.log(name.padEnd(24), result.decision.padEnd(10), result.read.padEnd(10), result.history);
  }
}

if (process.argv.length === 2) {
  demo();
} else if (process.argv.length === 3) {
  try {
    const result = assess(JSON.parse(readFileSync(process.argv[2], 'utf8')));
    console.log(JSON.stringify(result));
    const states = Object.values(result);
    if (states.includes('refused')) process.exitCode = 2;
    else if (states.includes('unknown') || states.includes('incomplete')) process.exitCode = 1;
  } catch (err) {
    console.error(err.message);
    process.exitCode = 2;
  }
} else {
  console.error('Usage: node check.mjs [copy-of-evidence.json]');
  process.exitCode = 2;
}
