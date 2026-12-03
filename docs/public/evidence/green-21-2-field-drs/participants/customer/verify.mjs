// Run after the checkpoint's top-level verify.mjs for signature verification.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL(path, import.meta.url));
const documents = new Map([
  ['bank-statement.json', '../../sale/bank-statement.json'],
  ['kitchen-ticket.json', '../../sale/kitchen-receipt.json'],
  ['local-observation.json', './local-observation.json'],
  ['order.json', '../../sale/order.json'],
]);

// Keep the participant's own manifest, including the original ticket filename.
const lines = read('./SHA256SUMS.txt').toString('utf8').trimEnd().split(/\r?\n/);
assert.equal(lines.length, documents.size, 'Unexpected manifest size');
const checked = new Set();
for (const line of lines) {
  const entry = /^([a-f0-9]{64})  ([\w.-]+)$/.exec(line);
  assert.ok(entry, 'Invalid SHA-256 entry');
  const [, expected, name] = entry;
  assert.ok(documents.has(name) && !checked.has(name), 'Unexpected or duplicate filename');
  const actual = createHash('sha256').update(read(documents.get(name))).digest('hex');
  assert.equal(actual, expected, name);
  checked.add(name);
}

const observation = JSON.parse(read('./local-observation.json'));
const order = JSON.parse(read(documents.get('order.json')));
assert.equal(observation.role, 'customer');
assert.equal(observation.order_id, order.order_id, 'Order in the local observation');
assert.equal(observation.world, order.run_id, 'World in the local observation');
console.log('PASS: all four customer manifest hashes match. The order, bank statement and kitchen ticket match the checkpoint copies. The local observation names the same order and world.');
