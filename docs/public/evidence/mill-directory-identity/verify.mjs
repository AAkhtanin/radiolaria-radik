// SPDX-License-Identifier: AGPL-3.0-only
// Derived from the published mill-discovery-choice verifier at 20d9c40.
import {readFileSync, readdirSync, lstatSync} from 'node:fs';
import {join, dirname, basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {X509Certificate, createHash, createPublicKey, verify} from 'node:crypto';
import assert from 'node:assert/strict';
const root=dirname(fileURLToPath(import.meta.url)), folder=join(root,'evidence');
const eq=assert.strictEqual, same=assert.deepStrictEqual;
assert.equal(JSON.parse('1',(_,v,c)=>c?.source),'1','Use Node.js 22.12+ with JSON source support');
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
const parse=text=>JSON.parse(text,(_,value,context)=>
    typeof value==="number" && !Number.isSafeInteger(value) ? BigInt(context.source) : value);
// Preserve integer nanoseconds in signed byte strings. Protocol objects use sorted ASCII keys.
function encode(x, pretty=false, pad="") {
    if(typeof x==="bigint")return x.toString();
    if(x===null||typeof x!=="object")
        return JSON.stringify(x).replace(/[\u007f-\uffff]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
    const child=pretty?pad+"  ":"", array=Array.isArray(x);
    const parts=array ? x.map(v=>encode(v,pretty,child)) :
        Object.keys(x).sort().map(k=>encode(k)+(pretty?": ":":")+encode(x[k],pretty,child));
    const line=pretty&&parts.length?"\n":"";
    return (array?"[":"{")+(line?line+child:"")+parts.join(","+line+child)+(line?line+pad:"")+(array?"]":"}");
}
const raw=x=>encode(x), pretty=x=>encode(x,true)+"\n", digest=x=>sha(raw(x));

const loadAt=path=>parse(readFileSync(join(root,path),'utf8'));
function load(name){
    const text=readFileSync(join(folder,name+'.json'),'utf8');
    const obj=parse(text);
    eq(raw(obj)+'\n',text,name+' canonical');
    return obj;
}

const render=process.argv.length===3&&process.argv[2]==='--render';
if(!render){
const manifest=loadAt('manifest.json');
const actual=readdirSync(root,{recursive:true}).filter(k=>{
    const st=lstatSync(join(root,k));
    assert(st.isFile()||st.isDirectory(),'only regular files and directories');
    return st.isFile()&&k!=='manifest.json'&&basename(k)!=='.DS_Store';
}).sort();
same(actual,Object.keys(manifest).sort(),'manifest paths');
for(const name of actual){
    const bytes=readFileSync(join(root,name));
    same({sha256:sha(bytes),bytes:bytes.length},manifest[name],name);
}
}
const ns=1000000000n, sec=t=>Number(t/ns), version="green.public_service_document.v01";
const only=xs=>{eq(xs.length,1,"expected exactly one matching record");return xs[0];};
const hex=(value,n=64)=>assert(typeof value==="string"&&value.length===n&&/^[a-f0-9]+$/.test(value));
const order=(...times)=>times.forEach((t,i)=>{
    assert(typeof t==="bigint"&&t>0n&&(i===0||times[i-1]<=t),"nanosecond chronology");
});
const fresh=(set,x)=>{assert(!set.has(x),"reused identity or reference");set.add(x);};
const fields=(obj,map)=>{for(const [k,v] of Object.entries(map))same(obj[k],v,k);};
const commonTerms={quantity:1,currency:"GAME_EUR",unit:"1 kg bag",delivery:"local_pickup"};
const allIn="ALL_IN_AT_PICKUP";
const legacySchema="domain.public_terms.v01";
const allInSchema="domain.public_terms.v02";
const anchors=new Set(), signatures=new Set(), nonces=new Set(), cases=new Set(), statements=new Set();
function valid(cert,t){
    const ms=Number(t/1000000n);
    assert(Date.parse(cert.validFrom)<=ms&&ms<Date.parse(cert.validTo),"certificate lifetime");
}
function key(card,t){
    anchors.add(card.signer);
    const cert=new X509Certificate(card.certificate);
    eq(sha(cert.raw),card.signer);assert(cert.verify(cert.publicKey));valid(cert,t);
    return cert.publicKey;
}
function signed(card,message,purpose,t){
    const {signature,...payload}=message;
    same(payload,{purpose,version,value:message.value});
    assert(typeof signature==="string"&&/^(?:[a-f0-9]{2})+$/.test(signature));
    assert(verify("sha256",Buffer.from(raw(payload)),key(card,t),Buffer.from(signature,"hex")),"signature");
    signatures.add(digest(message));return message.value;
}
function exchange(card,span,operation,data){
    const {request:q,reply:a}=span;
    same(q,{operation,version,nonce:q.nonce,data});
    eq(span.operation,operation);eq(span.signer,card.signer);
    hex(q.nonce);fresh(nonces,q.nonce);
    const v=signed(card,a,"reply."+operation,a.value.received_ns);
    same(v,{request_sha256:digest(q),nonce:q.nonce,received_ns:v.received_ns,finished_ns:v.finished_ns,result:v.result});
    // No cross-machine ordering claim. Only compare endpoints on the same clock.
    order(span.started_ns,span.ended_ns); order(v.received_ns,v.finished_ns);
    return v.result;
}

function attested(doc,pub){
    hex(pub); anchors.add(pub);
    const authority=createPublicKey({key:Buffer.from('302a300506032b6570032100'+pub,'hex'),format:'der',type:'spki'});
    hex(doc.signature,128); same(Object.keys(doc).sort(),['signature','value']);
    assert(verify(null,Buffer.from(raw(doc.value)),authority,Buffer.from(doc.signature,'hex')),'issuer signature');
    statements.add(digest(doc));
    return doc.value;
}
function search(card,span,words){
    const res=exchange(card,span,'DOMAIN_SEARCH',{terms:words});
    const tags=res.advertisements.map(ad=>{
        const a=signed(ad.value.endpoint,ad,'owner.public_listing',span.reply.value.received_ns);
        assert(a.issued<=sec(span.started_ns)&&sec(span.ended_ns)<a.until);
        for(const term of words) assert(a.terms.includes(term));
        return digest(ad);
    });
    same(res.resolution.records,tags.map(s=>'offer:'+s));
    return tags;
}
const publicOnly='PUBLIC_ONLY';
const publicQuestion={reading:'PUBLIC_ONLY',policy:null,policy_id:null,policy_sha256:null};
function quote(q,opened,read){
    eq(opened.kind,'OPEN');
    const ad=opened.listing,a=ad.value, tag=digest(ad), card=a.endpoint;
    const visitor=opened.data.card, span=read.proof, reply=span.reply.value, seller=card.signer;
    assert(q.matches.includes(tag));
    same(search(q.directory,opened.confirmed,q.words),q.matches);
    fields(opened,{owner:q.owner,search:q.id,authorization:'READ_ONCE',route:'DIRECTORY',
        scope:q.scope,directory:q.directory,words:q.words});
    eq(read.checked,sec(span.ended_ns));
    fields(read,{kind:'READ',owner:q.owner,opened:opened.id});
    anchors.add(visitor.signer);
    const ask=signed(visitor,opened.data.request,'domain.ask',opened.at_ns);
    hex(ask.case,32);fresh(cases,ask.case);
    same(ask,{case:opened.case,target:seller,quantity:1,listing:tag,until:a.until});
    assert(seller!==visitor.signer&&seller!==q.directory.signer);
    order(q.at_ns,opened.confirmed.started_ns,opened.confirmed.ended_ns,opened.at_ns,span.started_ns,span.ended_ns,read.at_ns);
    const got=exchange(card,span,'DOMAIN_QUOTE',opened.data);
    const answer=signed(card,got.offer,'domain.offer',reply.received_ns);
    const doc=signed(card,got.document,got.document.value.schema,reply.received_ns);
    assert([legacySchema,allInSchema].includes(doc.schema));
    fields(doc,{listing:tag,issuer:seller,package:a.descriptor.package_sha256,owner:a.owner,revision:a.revision,until:a.until});
    eq(a.descriptor.reserve,null);
    eq(doc.terms.quantity,1);
    assert(doc.available>=1&&Number.isSafeInteger(doc.terms.price_minor)&&doc.terms.price_minor>0);
    same(answer,{listing:tag,case:opened.case,request_sha256:digest(opened.data.request),visitor:visitor.signer,issuer:seller,
        issued:answer.issued,until:doc.until,owner_data_sha256:doc.inventory,package_sha256:doc.package,
        result_type:'green.domain.availability.v01',document:{item:doc.item,label:doc.product,eligible:1,available:doc.available}});
    assert(sec(reply.received_ns)<=answer.issued&&answer.issued<=sec(reply.finished_ns));
    assert(doc.issued<=sec(span.started_ns)&&sec(span.ended_ns)<doc.until);
    const document=digest(got.document), quoted=digest(got.offer);
    const verified={signature:'VERIFIED',document,seller,action:false};
    if(q.policy){
        const p=q.policy;
        const att=attested(got.credential,p.issuer);
        fields(att,{subject:seller,issuer:p.issuer,schema:'green.supplier_attribute.v01',attribute:p.attribute});
        assert(att.issued<=read.checked&&read.checked<att.until);
        eq(doc.product,p.product); fields(doc.terms,commonTerms); assert(doc.terms.price_minor<=p.ceiling_minor);
        same(read.verdict,{...verified,admitted:true,reason:'FITS',applicable:true});
    }else{
        fields(q,publicQuestion);fields(opened,publicQuestion);
        eq(got.credential,null);
        same(read.verdict,{...verified,reason:publicOnly,admitted:false,applicable:null});
    }
    const {issuer,...data}=doc;
    return {got,input:{seller,buyer:visitor.signer,case:opened.case,read:read.id,opened:opened.id,quote:quoted,
           reply_sha256:digest(span.reply),history_sha256:digest({opened,read,historical:true}),at_ns:read.at_ns},
           item:{...data,document,seller,read:read.id,quote:quoted,price_minor:doc.terms.price_minor}};
}
function query(row,words){
    fields(row,{kind:'SEARCH',words});
    eq(row.proof.signer,row.directory.signer);
    same(search(row.directory,row.proof,words),row.matches);
    order(row.proof.ended_ns,row.at_ns);
}
function local(rows){
    const [p,s,q,o,r]=rows;
    eq(p.kind,'POLICY');
    same(p.policy,{profile:'green.read_policy.v01',product:'Wheat flour',attribute:'inspected',
        ceiling_minor:300,issuer:p.policy.issuer,...commonTerms});
    fields(s,{kind:'SOURCE',action:'SEARCH',address:'127.0.0.1:'+s.card.port,owner:p.owner});
    same(search(s.card,s.proof,[]),[]);
    order(p.at_ns,s.proof.started_ns,s.proof.ended_ns,s.at_ns,q.proof.started_ns);
    const bindings={owner:p.owner,scope:s.id,directory:s.card,policy:p.policy,policy_id:p.id,policy_sha256:digest(p.policy)};
    fields(q,bindings);query(q,['flour']);
    assert(sec(rows.at(-1).at_ns)<s.until);
    if(!o){same(q.matches,[]);return;}
    fields(o,bindings);
    eq(q.matches.length,1);
    const got=quote(q,o,r).got;
    eq(got.document.value.terms.price_minor,245);
    return got.document;
}
function move(x){
    const [a,b]=[x.before,x.confirmed].map(rows=>rows[1].card);
    const doc=local(x.before);
    local(x.removed);
    same(x.removed[1].card,a);
    same(local(x.confirmed),doc,'same signed terms on both routes');
    eq(new Set([x.before,x.removed,x.address,x.confirmed].map(r=>r[0].owner.installation)).size,4);
    const [p,stop]=x.address;
    same(p.policy,x.confirmed[0].policy);eq(x.address.length,2);same(x.dials,[]);
    eq(stop.reachability,'NOT_TESTED','M1 address observation');
    fields(stop,{kind:'IDENTITY_REQUIRED',policy_id:p.id,owner:p.owner,policy:x.confirmed[0].policy,
        address:'127.0.0.1:'+b.port,reachability:'NOT_TESTED',words:['flour']});
    assert(a.signer!==b.signer);
    const [policy,source,q]=x.confirmed;
    const actions=seat=>x.inputs.filter(i=>i.seat===seat).map(i=>i.body);
    const act=(k,value)=>({action:'domain_discovery_'+k,value});
    const choice=policy=>({policy:policy.id,words:'flour'});
    same(actions('Seat09'),[act('policy',p.policy),act('address',{address:stop.address,choice:choice(p)})]);
    same(actions('Seat10'),[act('policy',policy.policy),act('inspect',b),act('trust',{action:'SEARCH',address:stop.address,card:b}),
        act('find',{scope:source.id,choice:choice(policy)}),act('read',{search:q.id,listing:q.matches[0]})]);
    const [[pub,withdraw],[lost,check]]=x.routes;
    const ad=x.before[3].listing,tag=digest(ad),seller=ad.value.endpoint;
    eq(exchange(a,pub.proof,'PUBLISH',{ad}).advertisement,tag);
    fields(lost,{state:'UNKNOWN',operation:'PUBLISH',listing:tag,source:b.signer});
    fields(check,{state:'VISIBLE',prior:'UNKNOWN',source:b.signer});
    assert(search(b,check.proof,ad.value.terms).includes(tag));
    const request=withdraw.proof.request.data.request;
    same(signed(seller,request,'owner.withdraw_listing',withdraw.started_ns),{advertisement:tag,signer:seller.signer});
    eq(exchange(a,withdraw.proof,'WITHDRAW',{request,card:seller}).withdrawn,tag);
    order(pub.ended_ns,x.before.at(-1).at_ns,lost.started_ns,lost.ended_ns,check.started_ns,
          check.ended_ns,withdraw.started_ns,withdraw.ended_ns,x.removed[2].at_ns,stop.at_ns,source.at_ns);
    return x.removed[2];
}



// The historical evidence is verified separately.
import {page} from './view.mjs';
const old=load('move'), zero=move(old);
eq(sha(readFileSync(join(folder,'move.json'))),'e53eff1ebe7189abb2bd73082d189401545a7b070372871a6f43de6ca17af819');
same(zero.proof.request.data,{terms:['flour']});
same(zero.proof.reply.value.result.advertisements,[]);
const plan=load('plan'), witness=load('witness'), runs=load('trials'), reports=load('observations');
const {initial,snapshot,policy,listing,offer,card,question,credential,placement}=plan;
const certTime=t=>BigInt(t)*1000000n;
eq(sha(raw(plan)+'\n'),witness.projected_plan);
hex(witness.plan);
eq(witness.acquisition_sha256,plan.acquisition_sha256);
eq(plan.files,witness.snapshot_manifest_entries);
eq(witness.status,'WITNESSED_M1B_CLOSEOUT');
same(plan.ordered_sources,[null,'owner','control']);
eq(plan.schema,'green.m1b.closeout.v1');
eq(plan.card_sha256,digest(card));
eq(plan.document_sha256,digest(offer));
eq(plan.listing_sha256,digest(listing));
eq(plan.address,'127.0.0.1:'+card.port);
same(question,{words:'flour',policy:policy.id});
eq(sha(raw(plan.references)+'\n'),plan.acquisition_sha256);
const refs=new Map();
same(plan.references.map(x=>x.role),['owner','control']);
for(const rec of plan.references){
    eq(rec.source,'owner store / tls_certificate.pem');
    eq(sha(rec.pem),rec.pem_sha256);
    const cert=new X509Certificate(rec.pem);
    assert(cert.verify(cert.publicKey));
    eq(sha(cert.raw),rec.fingerprint,'independent DER fingerprint');
    valid(cert,certTime(rec.acquired_ms));
    assert(certTime(rec.acquired_ms)<=plan.at);
    refs.set(rec.role,rec.fingerprint);
}
assert(refs.get('owner')!==refs.get('control'));
eq(refs.get('owner'),card.signer);
eq(plan.references[0].pem,card.certificate);
assert(old.confirmed[1].card.signer!==card.signer);
assert(old.confirmed[4].verdict.document!==digest(offer));
key(card,plan.at);
same(policy.owner,initial.owner);
hex(snapshot);
eq(policy.kind,'POLICY');
eq(initial.owner.build,'54834ae58f1fc61f0c9c9a063bb8cc8eda0c4b1ace654ad7322c1cae86a388da');
fields(initial,{contacts:false,configuration:['conversation','owner'],directory:null,lookup:null,services:[],
    discovery:{active:[],events:[policy],hosting:null}});
eq(Object.keys(initial.counts).length,17);
for(const [k,n] of Object.entries(initial.counts))eq(n,k==='discovery'?1:0,'clean store '+k);
for(const k of ['discovery','jobs','domain_cases','domain_offers','turns','directory_reads','domain_searches','domain_reservations'])
    assert(k in initial.counts);
const ad=listing.value, mill=ad.endpoint;
fields(placement,{state:'PUBLISHED',listing:digest(listing),operation:'PUBLISH',source:card.signer});
eq(exchange(card,placement.proof,'PUBLISH',{ad:listing}).advertisement,digest(listing));
same(plan.before.ads,[listing]);same(plan.before.removed,[]);
order(placement.started_ns,placement.proof.started_ns,placement.proof.ended_ns,placement.ended_ns,policy.at_ns,plan.before.at,plan.at);
signed(mill,listing,'owner.public_listing',plan.at);
signed(mill,offer,'domain.public_terms.v01',plan.at);
same(offer.value.terms,{...commonTerms,price_minor:245});
same(ad.terms,['flour','wheat']);
eq(ad.descriptor.reserve,null);
eq(offer.value.listing,digest(listing));
eq(offer.value.product,policy.policy.product);
eq(offer.value.until,ad.until);
eq(offer.value.issued,ad.issued);
eq(policy.policy.ceiling_minor,300);
assert(ad.issued<=sec(plan.at)&&sec(plan.at)<ad.until);
const pids=new Set(), sessions=new Set();
const peers=load('peers'), decisions=load('operator'), traces=load('traces');
const {guard,admission}=plan;
const {timeline,withdrawal}=peers;
function mark(tag,label){
    return only(timeline.filter(x=>x.tag===tag&&(!label||x.label===label)));
}
eq(mark('PLAN_READY').digest,witness.plan);
eq(mark('WITNESSED').digest,witness.record);
order(mark('ready','directory').at,plan.identity_created.created,certTime(plan.references[0].acquired_ms),
    certTime(plan.references[1].acquired_ms),mark('ready','mill').at,placement.started_ns,
    mark('ready','setup').at,policy.at_ns,mark('closed','setup').at,guard.began,guard.ended,
    plan.at,mark('PLAN_READY').at,witness.witnessed_ns,mark('WITNESSED').at);
eq(admission.port,admission.preflight.port);
key(admission.preflight,plan.at);
assert(admission.preflight.signer!==card.signer);
const att=attested(credential,policy.policy.issuer);
fields(att,{subject:mill.signer,issuer:policy.policy.issuer,attribute:policy.policy.attribute,schema:'green.supplier_attribute.v01'});
const queryIDs=new Set();
function live(g){
    order(g.began,g.catalogue.at,g.ended);
    same(g.directory,guard.directory,'same live B child');
    same(g.supplier,guard.supplier,'same listening mill instance');
    fields(g.directory,{alive:true,card});
    assert(g.directory.child!==g.directory.adapter);
    fields(g.supplier,{listening:true,card:mill,listing:digest(listing),document:digest(offer),
        credential:digest(credential),until:ad.until});
    for(const x of [g.directory.child,g.directory.adapter,g.supplier.thread,g.supplier.adapter,g.supplier.fd])hex(x);
    hex(g.supplier.instance,32);
    same(g.catalogue.ads,[listing]);same(g.catalogue.removed,[],'listing still present');
    assert(Math.max(att.issued,ad.issued)<=sec(g.began)&&sec(g.ended)<Math.min(ad.until,att.until,initial.lease));
    key(card,g.ended);key(mill,g.ended);
}
live(guard);
function terminal(name,part){
    const rows=traces[name];
    const launched=part.ready.data, ended=part.closed.data;
    eq(rows[0].event,'start');eq(rows[0].data.pid,launched.pid);
    order(...rows.map(x=>x.at));
    const frames=rows.filter(x=>x.event==='frame').map(x=>x.data);
    same(frames,[part.ready,...part.actions.map(x=>({tag:'result',at:x.done,data:x.response})),part.closed],'durable frames');
    const inputs=rows.filter(x=>x.event==='input');
    same(inputs.map(x=>x.data),part.actions.map(x=>x.request),'inputs');
    for(const [i,x] of inputs.entries()){
        order(part.actions[i].at,x.at,part.actions[i].done);
        const returned=rows.filter(t=>t.event==='frame')[i+1];
        order(part.actions[i].done,returned.at,part.actions[i+1]?.at??ended.end);
    }
    const release=only(rows.filter(x=>x.event==='released'));
    eq(release.data.port,launched.bound);eq(ended.released,launched.bound);
    assert(launched.bound>=1024&&launched.bound<=65535);
    eq(ended.start,launched.began);
    const begin=mark('ready',name), end=mark('closed',name);
    order(rows[0].at,ended.start,part.ready.at,begin.at,release.at,ended.end,part.closed.at,rows.at(-1).at,end.at);
    eq(launched.pid,begin.pid);eq(end.pid,begin.pid);eq(end.exit,0);
    fresh(pids,launched.pid);
    same(launched.callbacks,admission.callbacks);
    eq(launched.wheels,admission.wheels);
    same(rows.filter(x=>x.event==='wire').map(x=>x.data),ended.traffic,'incremental packet log');
    return ended.traffic;
}
const purposes=new Map([[71,['trust','IDENTITY_PROBE']],[91,['find','FIRST_PRODUCT']],
     [115,['read','FRESHNESS_RECHECK']],[138,['read','SUPPLIER_READ']]]);
function packets(t){
    const exchanges=[];
    for(let i=0;i<t.length;){
        const dial=t[i++],sent=t[i++];
        eq(dial.kind,'dial');eq(sent?.kind,'sent');
        same(dial.message,sent.value);
        const [fn,purpose]=purposes.get(dial.line)??[];
        eq(dial.caller,'app.home_discovery.Discovery.'+fn,'buyer call site');
        const reply=t[i]?.kind==='received'?t[i++]:null;
        for(const x of [sent,reply].filter(Boolean)){
            eq(x.digest,digest(x.value));eq(x.size,Buffer.byteLength(raw(x.value)));
        }
        order(dial.observed,sent.observed,...(reply?[reply.observed]:[]));
        exchanges.push({dial,sent,reply,purpose});
    }
    return exchanges;
}
function bind(tx,span,peer,purpose){
    eq(tx.purpose,purpose,'physical purpose');
    eq(tx.dial.port,peer.port);
    same(tx.sent.value,span.request,'request body on wire');
    same(tx.reply?.value,span.reply,'response on wire');
    eq(tx.sent.digest,span.reply.value.request_sha256);
    eq(tx.sent.value.nonce,span.reply.value.nonce);
    order(span.started_ns,tx.dial.observed,span.reply.value.received_ns,span.reply.value.finished_ns,tx.reply.observed,span.ended_ns);
    if(span.operation==='DOMAIN_SEARCH')fresh(queryIDs,span.reply.value.result.resolution.query);
}
const action=(op,value)=>({action:'domain_discovery_'+op,value});
const observe={action:'observe',value:null};
const reviewedRows=[];
let previous=mark('WITNESSED').at;
eq(runs.length,3);eq(reports.length,runs.length);eq(decisions.length,runs.length);
assert(mark('WITHDRAW_BEGIN').at>runs.at(-1).post.ended,'withdrawal must follow the third observation');
order(...timeline.map(x=>x.at));
const {external,control}=peers;
same(Object.keys(external).sort(),['directory','mill','setup']);
eq(timeline.filter(x=>x.tag==='OBSERVED').length,runs.length);
for(const [i,r] of runs.entries()){
    const name='buyer-'+(i+1), steps=r.actions, boot=r.ready.data, decision=decisions[i];
    const sent=terminal(name,r);
    const tx=packets(sent);
    const product=tx.filter(x=>x.sent.value.operation==='DOMAIN_SEARCH'&&x.sent.value.data.terms.includes(question.words));
    const labels=tx.map(({purpose,sent,reply})=>({purpose,operation:sent.value.operation,words:sent.value.data.terms??null,
        request:sent.digest,reply:reply?.digest??null}));
    const source=plan.ordered_sources[i];
    eq(r.reference_source,source);same(r.question,question);eq(r.address,plan.address);
    fields(r.restore,{manifest:snapshot,root_preserved:true});
    same(decision.restore,r.restore);
    same(boot.state,initial,'identical initial kitchen and policy');
    eq(boot.new,false);eq(boot.preflight,null);
    same(boot.callbacks,admission.callbacks);eq(mark('closed',name).trace,r.trace_sha);
    live(r.pre);live(r.post);
    order(previous,r.restore.at,r.pre.began,r.pre.ended,boot.began,r.ready.at,
        ...steps.flatMap(x=>[x.at,x.done]),r.closed.data.end,r.closed.at,mark('closed',name).at,r.post.began,r.post.ended);
    previous=r.post.ended;
    const expected=source===null?null:refs.get(source);
    eq(r.received?.reference??null,expected,'reference provenance');
    same(decision.receipt,r.received,'same operator receipt');
    const inspect=steps.find(x=>x.request.action==='domain_discovery_inspect');
    const presented=inspect?.response.key??null;
    const comparison=expected===null||presented===null?'MISSING':expected===presented?'MATCH':'CONFLICT';
    eq(r.comparison,comparison);
    const operator=decision.consent.operator;
    same(decision.consent.actions,steps.filter(x=>x.done<=r.decided),'operator knew only completed actions');
    eq(decision.consent.decided,r.decided);
    eq(r.operator,operator);
    const obs=only(timeline.filter(t=>t.tag==='OBSERVED'&&t.index===i+1));
    eq(obs.decision,operator);
    order(r.post.ended,obs.at,runs[i+1]?.restore.at??mark('WITHDRAW_BEGIN').at);
    eq(operator,comparison==='MISSING'?'NO_IDENTITY':comparison==='MATCH'?'APPROVE_SEARCH':'WITHHOLD');
    const calls=steps.map(x=>x.request);
    const trust=steps.find(x=>x.request.action==='domain_discovery_trust');
    eq(Boolean(trust),operator==='APPROVE_SEARCH','operator consent');
    const journal=r.final.discovery.events.slice().reverse();
    const effective=r.final.discovery.active;
    const grant=effective.length?only(effective):null;
    same(journal[0],policy);same(r.final.owner,initial.owner);eq(r.final.policy,initial.policy);
    eq(r.final.lease,initial.lease);eq(r.final.directory,null);eq(r.final.lookup,null);
    eq(r.final.counts.domain_reservations,0);eq(r.final.counts.discovery,journal.length);
    for(const entry of journal.slice(1)){fresh(sessions,entry.id);same(entry.owner,initial.owner);}
    if(inspect){
        same(calls.slice(0,2),[action('inspect',card),observe]);
        same(inspect.response,{key:card.signer,address:plan.address});
        eq(r.card_sha256,digest(card));key(card,inspect.at);
        same(decision.comparison,{compared:r.compared,result:comparison,card:digest(card),presented});
        order(mark('ready',name).at,r.received.at,inspect.at,inspect.done,r.compared,steps[1].at,steps[1].done,r.decided,steps[2].at);
        same(steps[1].response,initial,'comparison grants nothing');same(r.before_consent,initial);
        assert(!raw(steps.slice(0,2)).includes(mill.signer));
    }else{
        eq(source,null);eq(decision.comparison,null);eq(r.received,null);
        assert(!('card_sha256' in r));
        order(r.ready.at,r.decided,steps[0].at);
        same(calls,[action('address',{address:plan.address,choice:question}),observe]);
        eq(journal.length,2);same(journal[1],steps[0].response);
        fields(journal[1],{kind:'IDENTITY_REQUIRED',reachability:'NOT_TESTED',address:plan.address,
            policy_id:policy.id,policy:policy.policy,policy_sha256:digest(policy.policy),words:['flour']});
    }
    let matches=null,read=null;
    if(trust){
        const [rule,s,q,o,end]=journal;
        eq(journal.length,5);
        assert(o.confirmed,'OPEN must contain a freshness proof');
        eq(end.proof.reply.value.request_sha256,digest(end.proof.request),'supplier reply belongs to another request');
        same(calls.slice(2),[action('trust',{action:'SEARCH',address:plan.address,card}),observe,
            action('find',{scope:s.id,choice:question}),action('read',{search:q.id,listing:q.matches[0]}),observe]);
        same(s,trust.response);same(s.card,card);same(grant,s,'effective SEARCH');
        same(r.after_consent,steps[3].response);
        same(r.after_consent.discovery,{active:[s],events:[s,policy],hosting:null});
        assert(!raw(steps.slice(0,4)).includes(mill.signer),'no advance supplier identity');
        assert(!raw([s.proof,initial]).includes(mill.signer));
        assert(!raw(calls).includes(mill.signer),'no seller supplied to Home');
        assert(s.until<=initial.lease&&s.until<=sec(s.at_ns)+3600&&sec(r.closed.at)<s.until);
        order(trust.at,s.proof.started_ns,s.proof.ended_ns,s.at_ns,trust.done);
        order(steps[4].at,q.proof.started_ns,q.proof.ended_ns,q.at_ns,steps[4].done,steps[5].at,o.confirmed.started_ns,end.at_ns,steps[5].done);
        same(q,steps[4].response);
        same(o.listing,listing);same(o.listing,q.proof.reply.value.result.advertisements[0]);
        eq(o.data.card.port,boot.bound,'real bound visitor port');
        same(end,steps[5].response);same(r.read_return,end,'actual returned READ');
        same(local(journal),offer,'same signed terms returned');
        same(end.proof.reply.value.result.credential,credential);
        same(q.matches,[digest(listing)]);
        eq(tx.length,4,'four observed exchanges');
        bind(tx[0],s.proof,card,'IDENTITY_PROBE');
        bind(tx[1],q.proof,card,'FIRST_PRODUCT');
        bind(tx[2],o.confirmed,card,'FRESHNESS_RECHECK');
        bind(tx[3],end.proof,mill,'SUPPLIER_READ');
        eq(product.length,2);eq(product[0],tx[1]);
        matches=product[0].reply?q.proof.reply.value.result.advertisements.length:null;
        read=end.id;
    }else{
        eq(grant,null);same(tx,[]);eq(r.final.contacts,false);
        if(inspect){same(calls.slice(2),[observe]);same(journal,[policy]);same(r.final,initial);}
    }
    same(r.final,steps.at(-1).response);
    const report=reports[i];
    eq(report.matches,matches,'product match count requires a verified product reply');
    same(report.requests,labels,'physical request purpose and proof');
    same(report,{operator,comparison,reference:expected,search_scope:grant?.id??null,
        requests:labels,matches,product_sent:product.length>0,supplier_read:read,
        reachability:tx.some(x=>x.reply)?'VERIFIED_REPLY':'NOT_TESTED',observer:'COMPLETE'});
    reviewedRows.push({r,rep:report,journal});
}
// Join all local liveness samples to their original adapter replies.
const samples=[guard,...runs.flatMap(r=>[r.pre,r.post])];
for(const [name,e] of Object.entries(external)){
    const {ready,closed,events,wire}=e;
    const start=mark('ready',name),stop=mark('closed',name);
    same(ready.callbacks,admission.callbacks);
    eq(start.pid,ready.pid);eq(stop.pid,start.pid);eq(stop.exit,0);
    fresh(pids,ready.pid);eq(ready.new,true);
    eq(only(events.filter(t=>t.event==='start')).data.pid,ready.pid);
    const release=only(events.filter(t=>t.event==='released'));
    eq(release.data.port,ready.bound);eq(closed.data.released,ready.bound);
    same(wire,closed.data.traffic);
    order(ready.began,start.at,release.at,closed.data.end,closed.at,stop.at);
    if(name==='setup'){same(wire,[]);same(e.health,[]);continue;}
    eq(e.health.length,samples.length);
    for(const [i,x] of e.health.entries()){
        const g=samples[i], who=name==='mill'?g.supplier:g.directory;
        same(x.request,{action:'monitor',value:null});same(x.response,who);
        eq(who.adapter,ready.pid);order(g.began,x.at,x.done,g.catalogue.at,g.ended);
    }
}
const b=external.directory, worker=external.mill;
const off=only(worker.events.filter(x=>x.event==='mill_stopped'));
const down=only(b.events.filter(x=>x.event==='directory_stopped'));
eq(off.data.instance,guard.supplier.instance);eq(down.data.child,guard.directory.child);
fresh(pids,guard.directory.child);
eq(control.host.response.child,guard.directory.child);
same(control.host.response.invitation.card,card);
same(control.enable.response.listing,listing);
eq(control.enable.request.value.terms.price_minor,offer.value.terms.price_minor);
same(control.stop.request,{action:'domain_stop',value:control.enable.response.domain});
order(previous,mark('WITHDRAW_BEGIN').at,control.stop.at,withdrawal.started_ns,
      withdrawal.proof.started_ns,withdrawal.proof.ended_ns,withdrawal.ended_ns,off.at,control.stop.done,
      mark('WITHDRAW_END').at,peers.after.at,mark('closed','mill').at,down.at,mark('closed','directory').at,peers.at);
const cancel=withdrawal.proof.request.data.request;
same(signed(mill,cancel,'owner.withdraw_listing',withdrawal.started_ns),{advertisement:digest(listing),signer:mill.signer});
eq(exchange(card,withdrawal.proof,'WITHDRAW',{request:cancel,card:mill}).withdrawn,digest(listing));
same(peers.after.ads,[listing]);same(peers.after.removed,[[mill.signer,digest(listing)]]);
same(peers.before_withdrawal.log,[placement]);
eq(peers.snapshot_after,snapshot);same(peers.finished_records,peers.records);
eq(peers.reservations,0);eq(peers.last.reserved,0);eq(peers.last.available,offer.value.available);eq(peers.last.serving,true);eq(peers.last.reserve_signer,null);
fields(peers.last,{listing,credential,document:offer});
same(mark('CLEANUP').leftovers,[]);
assert(!timeline.some(r=>r.tag==='INCOMPLETE'));
const {journal:[,,,opened,read]}=only(reviewedRows.filter(x=>x.rep.supplier_read));
same(peers.records,[{...opened.data,listing,offer:read.proof.reply.value.result.offer,native:null}],'mill ledger');
same(peers.claims,[]);
const issued=control.host.response.invitation;
function packet(entry,kind,value){
    eq(entry.kind,kind);same(entry.value,value);eq(entry.digest,digest(value));eq(entry.size,Buffer.byteLength(raw(value)));
}
function requestTriplet(rows,op,proof){
    const [dial,sent,received]=rows;
    eq(dial.kind,'dial');eq(dial.port,card.port);
    eq(dial.message.operation,op);
    packet(sent,'sent',dial.message);packet(received,'received',proof?.reply??received.value);
    order(dial.observed,sent.observed,received.observed);
    if(proof) same(sent.value,proof.request);
    else exchange(card,{started_ns:dial.observed,ended_ns:received.observed,request:dial.message,
        reply:received.value,operation:op,signer:card.signer},op,{});
}
eq(b.wire.length,3);
requestTriplet(b.wire,'INDEX');same(issued.challenge,b.wire[1].value);same(issued.proof,b.wire[2].value);
const m=worker.wire;
eq(m.length,11);
requestTriplet(m,'INDEX');
requestTriplet(m.slice(3),'PUBLISH',placement.proof);
packet(m[6],'received',read.proof.request);
packet(m[7],'sent',read.proof.reply);
order(read.proof.started_ns,m[6].observed,read.proof.reply.value.received_ns,read.proof.reply.value.finished_ns,m[7].observed,read.proof.ended_ns);
requestTriplet(m.slice(8),'WITHDRAW',withdrawal.proof);
for(const func of ['app.pilot_browser.Loopback.server_bind','app.home_domains.Domains.card',
        'app.home_discovery.Discovery.history','app.home_discovery.Discovery.read']){
    assert(admission.callbacks[func]);hex(admission.callbacks[func].sha256);
}
// Check the immutable edition after checking the meaning of each record.
const edition={"move":"e53eff1ebe7189abb2bd73082d189401545a7b070372871a6f43de6ca17af819","observations":"bec98ffb94ba805f68d46d33c9e78d2b5cdf228130f909ae0a18aaeb92347643","operator":"bc44597e5a110c29323a047036c020f7395512df974ccd9746879fb5a01b66fb","peers":"2357ccfcbe70a7e5ca9c8c538d4933ee4168bd9b302b25cd4921de82652783ce","plan":"c949d927ec62e66897844486e71c47dbf2f470d0b4a2065a87c08b959ebfe585","traces":"1cd1a1fdb6874399114e3974c3fc196f5ddeac01f97ff5975ea37028b4520503","trials":"32bf309a5c399501a1d8e92096944933688a1a009046e909a42fcbe441078cf1","witness":"711ec273b36fbf6654b088185dc6604dd251a8ce3aff4086b9749b94c1885c87"};
for(const [name,h] of Object.entries(edition))eq(sha(readFileSync(join(folder,name+'.json'))),h,'recorded edition '+name);
const html=page({rows:reviewedRows,plan,zero,old,digest,raw,witness,digestFile:edition.move});
if(render)process.stdout.write(html);
else {
    eq(sha(readFileSync(join(root,'index.html'))),sha(html),'rendered evidence');
    const args=process.argv.slice(2);
    assert(!args.length||args.length===2&&args[0]==='--expect','Use --expect owner, control or 64 hex digits');
    console.log('Evidence verified | one continuous window | recorded Home actions');
    for(const {rep,journal} of reviewedRows){
        console.log(rep.comparison,rep.operator,'SEARCH',rep.search_scope?'active at lookup':'absent',
            '| product sent',rep.product_sent,'| matches',rep.matches??(rep.product_sent?'— (no verified reply)':'— (no query)'),
            '| signed mill read',rep.supplier_read??'—','| observer',rep.observer);
        for(const q of rep.requests)console.log(q.purpose,q.operation,q.words??'signed request',q.reply?'verified reply':'unconfirmed');
        if(rep.supplier_read)console.log('Mill',offer.value.owner,'|',offer.value.terms.price_minor,offer.value.terms.currency,'cents |',journal.at(-1).verdict.reason,'| read only');
    }
    console.log(samples.length,'service samples | same B child, mill listener, listing and signed terms through last close | withdrawal verified');
    console.log('Earlier A after withdrawal | signed product matches',zero.matches.length);
    console.log('Verified across both studies | RSA envelopes',signatures.size,'| Ed25519 statements',statements.size,'| nonce-bound exchanges',nonces.size);
    if(args.length){
        const x=args[1].toLowerCase(), ref=refs.get(x)??x;
        hex(ref);
        const ok=ref===card.signer;
        console.log('\nHypothetical comparison only');
        console.log('Expected ',ref);
        console.log('Presented',card.signer);
        console.log(ok?'MATCH | operator would consent to read-only SEARCH':'CONFLICT | operator would withhold consent');
        console.log('No new permission, query or result. Recorded outcomes above are unchanged.');
    }
}
