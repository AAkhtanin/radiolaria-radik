// Offline verifier for the preserved three-player field session. Requires only Node.js.
import assert from 'node:assert/strict';
import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';

const read = name => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const keys = read('KEYS.json');
const vps = read('VPS.json');
const order = read('sale/order.json');
const bankStatement = read('sale/bank-statement.json');
const settlement = read('sale/bank-settlement.json');
const kitchenReceipt = read('sale/kitchen-receipt.json');
const world = 'portable:7920706dbb884b4db8b8ec094fcfcdc9';
const prefix = Buffer.from('302a300506032b6570032100', 'hex');

function canonical(value) {
  // Protocol encoding: sorted keys, compact JSON, ASCII-escaped UTF-16 code units.
  return JSON.stringify(value, (_key, item) => {
    if (item === null || typeof item !== 'object' || Array.isArray(item)) return item;
    return Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]]));
  }).replace(/[^\x00-\x7e]/g, unit => '\\u' + unit.charCodeAt(0).toString(16).padStart(4, '0'));
}
function digest(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}
const sha = value => digest(canonical(value));
function verifyBytes(message, publicHex, signatureHex) {
  assert.match(publicHex, /^[0-9a-f]{64}$/);
  assert.match(signatureHex, /^[0-9a-f]{128}$/);
  const key = createPublicKey({key: Buffer.concat([prefix, Buffer.from(publicHex, 'hex')]), format: 'der', type: 'spki'});
  assert(verify(null, message, key, Buffer.from(signatureHex, 'hex')), 'invalid Ed25519 signature');
}
function verifyRoot(envelope, role, purpose, manifestHash) {
  const {value, commitment, signature} = envelope;
  const signer = keys.participants[role];
  assert.equal(commitment.commitment_version, 'v0.1');
  assert.equal(commitment.commitment_scope, 'gate5:' + purpose + ':v01');
  assert.equal(commitment.transaction_id, 'transaction:gate5:reference');
  assert.equal(commitment.commitment_id, 'g5commit:' + sha({purpose, value}));
  assert.equal(commitment.artifact_hash, sha(value));
  assert.equal(commitment.manifest_hash, manifestHash);
  assert.equal(commitment.owner_root_id, signer.root);
  assert.equal(commitment.key_id, signer.key_id);
  assert.equal(signature.signature_version, 'v0.1');
  assert.equal(signature.algorithm, 'Ed25519');
  for (const key of ['commitment_id', 'transaction_id', 'owner_root_id', 'key_id']) {
    assert.equal(signature[key], commitment[key]);
  }
  const domain = Buffer.from('hedgehog.kernel.root_commitment.v01');
  const body = Buffer.from(canonical(commitment));
  const domainLength = Buffer.alloc(4);
  const bodyLength = Buffer.alloc(8);
  domainLength.writeUInt32BE(domain.length);
  bodyLength.writeBigUInt64BE(BigInt(body.length));
  const hash = digest(Buffer.concat([Buffer.from('HEDGEHOG_KERNEL_V01\0'), domainLength, domain, bodyLength, body]));
  assert.equal(signature.commitment_hash, hash);
  verifyBytes(Buffer.from(hash, 'hex'), signer.ed25519_public_hex, signature.signature_hex);
  return value;
}

assert.equal(vps.world, world);
assert.equal(keys.world, world);
assert.equal(vps.drs_service_ed25519, keys.drs.ed25519_public_hex);
assert.equal(vps.server_instance, keys.drs.server_instance);
assert.equal(vps.directory_receipts.length, 3);
assert.equal(vps.seen_ids, 3);
assert.deepEqual(vps.lobby.labels, ['A','B','C']);
for (const count of ['registrations','distinct_enrolled_player_keys','distinct_source_ipv4']) assert.equal(vps.lobby[count], 3);
assert.equal(vps.publications.length, 2);

const requestIds = new Set();
const nonces = new Set();
const descriptors = new Map();
function verifyDirectoryCopy(file, request, reply) {
  const local = read(file);
  assert.equal(local.roster, keys.roster_sha256);
  assert.deepEqual(local.request, request);
  assert.deepEqual(local.response.value, reply);
  const bytes = Buffer.from(canonical(['green.hosted_menu_directory.v01','NETWORK08_DISCOVERY_RESPONSE',local.roster,local.response.value]));
  verifyBytes(bytes, keys.drs.ed25519_public_hex, local.response.service_signature);
}
let foundPointer;
for (const [index, row] of vps.directory_receipts.entries()) {
  assert.equal(row.sequence, index + 1);
  const publishing = index < 2;
  const role = publishing ? 'pizzeria' : 'customer';
  assert.equal(row.role, role);
  const request = verifyRoot(row.signed_request, role, 'NETWORK08_DISCOVERY_REQUEST', keys.roster_sha256);
  const reply = row.stored_result;
  assert.equal(sha(row.signed_request), row.request_sha256);
  assert.equal(sha(reply), row.result_body_sha256);
  const {request_id, ...requestBody} = request;
  assert.equal(request_id, 'tcpdiscovery:' + sha(requestBody));
  assert.equal(request.version, 'green.network08_discovery_request.v01');
  assert.equal(request.operation, publishing ? 'PUBLISH' : 'DISCOVER');
  assert.equal(request.run_id, world);
  assert.equal(request.sender, role);
  assert.equal(request.recipient, 'drs');
  assert.match(request.nonce, /^[0-9a-f]{64}$/);
  assert(!requestIds.has(request_id) && !nonces.has(request.nonce), 'repeated directory request');
  requestIds.add(request_id);
  nonces.add(request.nonce);
  assert(Number.isSafeInteger(request.issued_at) && Number.isSafeInteger(request.deadline));
  assert(request.issued_at < request.deadline && request.deadline <= request.issued_at + 60);
  assert.equal(reply.run_id, world);
  assert.equal(reply.recipient, role);
  assert.equal(reply.request_ref, request_id);
  assert.equal(reply.nonce, request.nonce);
  assert.equal(reply.server_instance, keys.drs.server_instance);
  if (publishing) {
    const revision = index + 1;
    const descriptor = request.value.descriptor;
    assert.match(descriptor.value.artifact_manifest_ref, /^g5manifest:[0-9a-f]{64}$/);
    const pointer = verifyRoot(descriptor, 'pizzeria', 'POINTER', descriptor.value.artifact_manifest_ref.split(':')[1]);
    assert.equal(pointer.source_revision, revision);
    assert.equal(pointer.publisher_root_id, keys.participants.pizzeria.root);
    assert.equal(pointer.publisher_key_id, keys.participants.pizzeria.key_id);
    assert.equal(reply.kind, 'ACK');
    assert.deepEqual(reply.value, {pointer_ref: pointer.pointer_id});
    assert.deepEqual(vps.publications[index], {revision, request_id, descriptor_sha256: sha(descriptor)});
    verifyDirectoryCopy('seller/menu-r' + revision + '-publish-ack.json', request, reply);
    descriptors.set(revision, descriptor);
  } else {
    assert.deepEqual(request.value, {revision: 'CURRENT'});
    assert.equal(reply.kind, 'FOUND');
    verifyDirectoryCopy('customer-found.json', request, reply);
    assert.equal(reply.value.discovery_root, keys.drs.root);
    assert.deepEqual(reply.value.descriptor, descriptors.get(2));
    foundPointer = reply.value.descriptor.value;
    assert.deepEqual(reply.value.resolver.candidate_record_ids, [foundPointer.pointer_id]);
  }
}

assert.equal(order.run_id, world);
const {order_id: orderId, ...orderBody} = order;
assert.equal(orderId, 'gameorder:' + sha(orderBody));
assert.equal(orderId, 'gameorder:13702497cbd6afd759c485fd2c7f173f0fdd5b007804505bb3c5df8cee52b714');
assert.equal(order.offer_pointer_ref, foundPointer.pointer_id);
assert.equal(order.offer_body_sha256, foundPointer.body_sha256);
assert.equal(order.source_revision, foundPointer.source_revision);
assert.equal(order.payer, keys.participants.customer.root);
assert.equal(order.payee, keys.participants.pizzeria.root);
const paid = verifyRoot(bankStatement, 'bank', 'CHECKOUT_MERCHANT_STATEMENT', sha({
  profile:'green.private_checkout.v01', purpose:'MERCHANT_PAYMENT_DISPOSITION', issuer:keys.participants.bank.root, audience:order.payee
}));
const split = verifyRoot(settlement, 'bank', 'MERCHANT_TARIFF_SETTLEMENT', sha({
  version:'green.bank.merchant_tariff.v03', purpose:'MERCHANT_SETTLEMENT'
}));
const ticket = verifyRoot(kitchenReceipt, 'kitchen', 'CHECKOUT_KITCHEN_RECEIPT', sha(order));
assert.equal(paid.state, 'POSTED');
assert.equal(ticket.state, 'TICKET_ISSUED');
for (const record of [paid,split,ticket]) {
  assert.equal(record.order_sha256, sha(order));
  assert.equal(record.order_id, orderId);
  assert.equal(record.currency, order.currency);
}
assert.equal(paid.run_id, world);
assert.equal(split.world, world);
assert.equal(split.paid_statement_sha256, sha(bankStatement));
assert.equal(ticket.bank_receipt_ref, paid.receipt_id);
assert.equal(ticket.bank_receipt_sha256, sha(bankStatement));
assert.equal(paid.offer_body_sha256, foundPointer.body_sha256);
assert.equal(paid.offer_pointer_ref, foundPointer.pointer_id);
assert.equal(paid.source_revision, order.source_revision);
assert.equal(ticket.source_revision, order.source_revision);
assert.equal(order.amount_minor, 2175);
assert.equal(order.currency, 'GAME_EUR');
assert.equal(paid.amount_minor, order.amount_minor);
assert.equal(ticket.amount_minor, order.amount_minor);
assert.equal(split.gross, order.amount_minor);
assert.equal(split.fee, 44);
assert.equal(split.net, 2131);
assert.equal(split.net + split.fee, split.gross);
assert.match(ticket.ticket_id, /^kitchenticket:[0-9a-f]{64}$/);

console.log('Verified 11 Ed25519 signatures: 3 directory requests, 2 seller pointers, 2 DRS publication ACKs, 1 DRS lookup reply, 2 bank records, 1 kitchen receipt.');
console.log('Directory: the signed FOUND reply on the customer Mac matches the stored VPS result for menu revision 2 and the pointer and menu hash used in the order.');
console.log('Lobby snapshot reports 3 registrations, 3 distinct player keys and 3 distinct source IPv4 addresses.');
console.log('Order ' + orderId + ' | 21.75 GAME EUR posted | seller 21.31 | fee 0.44 | ticket ' + ticket.ticket_id);
