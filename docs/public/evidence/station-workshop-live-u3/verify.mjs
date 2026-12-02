// Read-only verifier for one retained experiment. Uses Node's built-in Ed25519 verifier.
import { createHash, createPublicKey, verify as verifySignature } from 'node:crypto';
import { readFileSync, realpathSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual as same } from 'node:util';

const root = realpathSync(dirname(fileURLToPath(import.meta.url)));
const enrollmentPin = 'f6e5bc98b4da0cc01f03f088b8200b504bd0554a420f6934ea44dd1c1a5f05bb';
function check(ok, reason) { if (!ok) throw Error(reason); }
function bytes(name) {
  check(/^[A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)*$/.test(name)
    && !name.split('/').some(s => s === '.' || s === '..'), 'invalid artifact name');
  const file = join(root, name);
  check(realpathSync(file) === file && statSync(file).isFile() && statSync(file).size <= 2000000, 'artifact boundary: '+name);
  return readFileSync(file);
}
const json = n => JSON.parse(bytes(n));
const evidence = n => json('evidence/'+n+'.json');
const sha = b => createHash('sha256').update(b).digest('hex');
// Signed JSON in this capture contains strings, booleans, null and safe integers.
function stable(v) {
  if (v === null || typeof v === 'string' || typeof v === 'boolean' || Number.isSafeInteger(v)) return JSON.stringify(v);
  if (Array.isArray(v)) return '['+v.map(stable).join(',')+']';
  check(typeof v === 'object', 'unsupported canonical value');
  return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}';
}
const digest = v => sha(stable(v).replace(/[^\x00-\x7f]/g, c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0')));
function domainHash(domain, obj) {
  const d=Buffer.from(domain,'ascii'), data=Buffer.from(stable(obj));
  const dl=Buffer.alloc(4), pl=Buffer.alloc(8);
  dl.writeUInt32BE(d.length); pl.writeBigUInt64BE(BigInt(data.length));
  return sha(Buffer.concat([Buffer.from('HEDGEHOG_KERNEL_V01\0'),dl,d,pl,data]));
}

function verify() {
  check(sha(bytes('evidence/public_enrollment.json'))===enrollmentPin,'trusted enrollment');
  const roster=evidence('public_enrollment'), rosterDigest=digest(roster), keys={};
  for (const [role,peer] of Object.entries(roster.peers)) {
    const k=peer.keys, hex=k.public_key_hexes[0];
    check(k.algorithm==='Ed25519' && k.key_set_version==='v0.1' && same(k.root_ids,[peer.root]) &&
      k.key_ids.length===1 && k.public_key_hexes.length===1 && /^[0-9a-f]{64}$/.test(hex),'key enrollment');
    const id=domainHash('hedgehog.kernel.root_key_id.v01',{algorithm:'Ed25519',root_id:peer.root,public_key_hex:hex});
    const binding={root_id:peer.root,key_id:id,public_key_hex:hex};
    check(id===k.key_ids[0] && k.key_set_id===domainHash('hedgehog.kernel.trusted_root_key_set.v01',
      {key_set_version:'v0.1',algorithm:'Ed25519',bindings:[binding]}),'enrolled key identity');
    keys[role]=createPublicKey({key:Buffer.from('302a300506032b6570032100'+hex,'hex'),format:'der',type:'spki'});
  }
  function signed(env, role, purpose) {
    const peer=roster.peers[role], c=env.commitment, s=env.signature;
    check(c.owner_root_id===peer.root && c.key_id===peer.keys.key_ids[0] && c.commitment_scope==='gate5:'+purpose+':v01'
      && c.commitment_version==='v0.1' && c.transaction_id==='transaction:gate5:reference' && c.manifest_hash===rosterDigest
      && c.artifact_hash===digest(env.value) && c.commitment_id==='g5commit:'+digest({purpose,value:env.value}),'signed scope: '+purpose);
    const hash=domainHash('hedgehog.kernel.root_commitment.v01',c);
    check(s.owner_root_id===peer.root && s.key_id===c.key_id && s.commitment_id===c.commitment_id && s.transaction_id===c.transaction_id
      && s.algorithm==='Ed25519' && s.signature_version==='v0.1' && s.commitment_hash===hash && /^[a-f0-9]{128}$/.test(s.signature_hex)
      && verifySignature(null,Buffer.from(hash,'hex'),keys[role],Buffer.from(s.signature_hex,'hex')),'signature: '+purpose);
    return env.value;
  }
  const station=roster.peers.station.root, workshop=roster.peers.provider.root;
  function match(request,offer) {
    const q=signed(request,'station','CASE_QUESTION'), v=signed(offer,'provider','CASE_DOCUMENT');
    check(v.request_id===q.id && v.request_digest===digest(request) && v.case===q.case,'offer_request_binding');
    check(v.document_sha256===digest(v.document) && v.issued<=v.until && v.until===q.until && q.until<=roster.until,'offer contents/issued period');
    return v.document;
  }
  function chain(r) {
    const q=r.request.value, d=match(r.request,r.offer);
    check(q.source === station && q.target === workshop && station !== workshop && q.contract === roster.contract && q.quantity === 35, 'station question and workshop target');
    const discovery=signed(r.discovery,'directory','DISCOVERED'), loc=signed(discovery.locator,'provider','CASE_LOCATOR');
    check(same(discovery.query,{contract:q.contract,id:q.id}) && discovery.record==='locator:'+digest(discovery.locator)
      && loc.root===workshop && loc.package===roster.package && loc.port===roster.peers.provider.port
      && loc.contract===q.contract && loc.until===roster.until,'discovered locator');
    check(same(signed(r.consumption,'station','CASE_CONSUMED'),{request:q.id,document:digest(d),offer:digest(r.offer),
      discovery:digest(r.discovery),case:q.case,decision:r.decision}),'station acceptance');
    return d;
  }
  const first=evidence('first_receipt'), last=evidence('final_receipt');
  const denied=chain(first), proposal=chain(last);
  const original=first.request.value.id, next=last.request.value.id;
  const replay = evidence('case-replay');
  const {id: firstId, ...question} = first.request.value;
  const {id: nextId, ...repeatedQuestion} = last.request.value;
  check(firstId !== nextId && same(question, repeatedQuestion), 'linked distinct requests for the same case');
  check(denied.status === 'WORKSHOP_OWNER_REQUIRED' && denied.next_decision_owner === workshop, 'signed owner referral');
  const envelope = evidence('author-grant');
  const grant = signed(envelope, 'provider', 'WORKSHOP_AUTHOR_SCOPE');
  check(grant.id === original && grant.case === question.case && grant.quantity === question.quantity
    && grant.request_digest === digest(first.request) && grant.original_offer_sha256 === digest(first.offer)
    && grant.root === workshop && grant.installation === roster.peers.provider.installation
    && grant.bookings === 0 && grant.retries === 0 && same(grant.role_limits, {architect: 1, orchestrator: 1})
    && grant.exam_inputs_each === 8000 && grant.green_exams === 1 && grant.peer_exams === 1, 'separate signed workshop grant');
  check(replay.grant_decision.decision === 'ACCEPT' && replay.grant_decision.target_root_id === workshop
    && replay.grant_decision.selected_candidate_id === 'author:'+digest(grant)
    && replay.send.grant === digest(envelope) && replay.send.request === original, 'recorded grant use');
  check(proposal.status === 'PROPOSAL' && proposal.original_request === original
    && proposal.original_offer_sha256 === digest(first.offer) && same(proposal.basis, grant.basis)
    && same(proposal.interval, [95, 130]) && proposal.interval[1]-proposal.interval[0] === grant.quantity, 'signed continuation and interval');
  console.log('PASS  Two signed chains, separate workshop grant, and linked continuation in the same case.');
  for (const [request, offer] of [[first.request, last.offer], [last.request, first.offer]]) {
    let reason;
    try { match(request, offer); } catch (error) { reason = error.message; }
    check(reason === 'offer_request_binding', 'crossed request and offer must be rejected at binding');
  }
  console.log('PASS  Both authentic offers rejected when paired with the other request.');

  const initial = replay.initial;
  check(initial.id === original && initial.case === question.case && initial.signed_disposition === digest(first.offer)
    && initial.author_attempts === 0 && initial.module_installations === 0 && initial.station_attempts === 0
    && initial.workshop_attempts === 0 && initial.bookings === 0, 'recorded initial state');
  const sourceHash = sha(bytes('author.wat'));
  const wasm = bytes('accepted.wasm'), moduleHash = sha(wasm);
  check(sourceHash === '635a8809a328152554f2e8121c773cf35d8847c5ec9168d83e3d6468436f9bc3'
    && moduleHash === proposal.native_module, 'WAT source pin and signed module hash');
  const compiled = new WebAssembly.Module(wasm);
  check(WebAssembly.Module.imports(compiled).length === 0
    && same(WebAssembly.Module.exports(compiled), [{name:'transform',kind:'function'}]), 'pure transform interface');
  const {transform} = new WebAssembly.Instance(compiled).exports;
  // Two six-bit availability masks. The first common set bit selects one of six positions.
  function expected(input) {
    if (input > 4096) return 0;
    const word = input-1;
    for (let i=0; i<6; i++) if ((word & (1<<i)) && (word & (1<<(i+6)))) return i+1;
    return 0;
  }
  const {green, workshop: peer} = replay.hosts;
  check(green.binding.root !== workshop && peer.binding.root === workshop
    && green.installation !== peer.installation, 'distinct roots and admissions');
  for (const [name, host, parentId] of [['green',green,proposal.green_parent], ['workshop',peer,proposal.native_parent]]) {
    const binding = host.binding, install = host.install, accept = host.accept;
    check(install.decision === 'ACCEPT' && install.target_root_id === binding.root
      && install.selected_candidate_id === 'selection:'+digest({module:moduleHash,need:host.need,source:sourceHash})
      && accept.decision === 'ACCEPT' && accept.target_root_id === binding.root
      && accept.selected_candidate_id === 'selection:'+digest(binding) && binding.need === host.need
      && binding.module === moduleHash && binding.installation === host.installation && binding.parent === parentId
      && same(binding.interval,proposal.interval), 'recorded admission: '+name);
    const exam = evidence(name+'-exam');
    check(exam.status === 'SUCCEEDED' && exam.return_code === 0 && exam.process_reaped && exam.phase === 'complete'
      && exam.wasm_sha256 === moduleHash && exam.trials.length === 8000, 'exam summary: '+name);
    check(exam.trials.every(([v,out],i) => v === i+1 && expected(v) === out && transform(v) === out), 'exam replay: '+name);
    const child = host.child, parent = host.parent;
    check(host.child_input === 843 && same(host.use_trial.slice(0,2),[843,4]) && transform(host.child_input) === 4
      && child.admission_id === host.installation && child.outcome === 'SUCCEEDED' && child.result_id === binding.guest
      && child.output[0].value === 4 && host.selection === child.output[0].value
      && host.parent_uses.some(f => f.source_artifact_id === child.result_id && f.output_field === '/value' && f.disposition === 'USED')
      && parent.result_id === parentId && parent.outcome === 'SUCCEEDED' && host.duration === grant.quantity
      && same(JSON.parse(parent.output[0].value),proposal.interval), 'child to signed parent result: '+name);
    console.log('PASS  '+name+' Host: 8,000 recorded answers match the Wasm and the oracle. Child 843 → 4 joined to the signed parent result ID.');
  }
  const close = replay.closure;
  check(same(replay.roles,[{role:'orchestrator',outcome:'COMPLETED'},{role:'architect',outcome:'COMPLETED'}])
    && close.case === question.case && same(close.model_attempts,[0,2]) && close.restart_read_with_directory_and_provider_stopped
    && same(close.provider_requests.slice().sort(),['run-'+original,'run-'+next].sort()), 'recorded role counts and passive readback');
  console.log('PASS  Projections record zero initial author calls and installs, two completed roles, and passive readback.');
}
try { verify(); } catch (error) { console.error('FAIL  '+error.message); process.exitCode = 1; }
