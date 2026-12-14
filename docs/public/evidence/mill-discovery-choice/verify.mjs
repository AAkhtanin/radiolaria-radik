// Offline partial replay. Codec and comparison assertions adapted from Green M3.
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
const origin=loadAt('origins.json');
for(const [file,p] of Object.entries(origin.sources)) eq(p.sha256,manifest[file].sha256,'effective module '+file);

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
const baseRule={profile:"green.kitchen_comparison.v01",criterion:"LOWEST_COST",product:"Wheat flour",
                ...commonTerms,basis:allIn,min_seconds:60};
const readOnly={action:false,admitted:false};
const publicOnly="PUBLIC_INFORMATION_ONLY";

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
    search(s.card,s.proof,[]);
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
    console.log('M1   A → B · address only stops · flour finds identical terms',digest(doc));
}

const instant=s=>BigInt(s)*ns;
function reviewed(card,op,record){
    const {review,statement}=record, m=statement.value.material;
    const value=signed(card,statement,'pickup.'+op+'.v01',instant(m.issued));
    same(value,{decision:review.result.decision_id,root_sha256:digest(review),material:m});
    const refs={transaction_id:'transaction:'+digest(m),target_root_id:'root:green:installation:'+m.installation};
    fields(review.input,refs);
    fields(review.result,{...refs,decision:'ACCEPT',permission_created:false,selected_candidate_id:'candidate:'+digest(m)});
    assert(m.issued<m.until);
    return m;
}
function handoff(x){
    const {buyer,packet,cut,forks}=x,doc=local(buyer);
    const {order:{approval,receiver,quote:q}}=packet;
    const [, , ,opened,read]=buyer, rule=buyer[0].policy;
    same(q,{rule,data:opened.data,listing:opened.listing,response:read.proof,read:digest({opened,read,historical:true})});
    const visitor=q.data.card, endpoint=q.listing.value.endpoint, cook=receiver.card;
    const seller=endpoint.signer, recipient=cook.signer, lot='WG-18';
    eq(new Set([seller,recipient,visitor.signer]).size,3);
    const dest=reviewed(cook,'receiver',receiver.address);
    fields(dest,{signer:recipient,profile:'green.kitchen.bag.v01'});
    const m=reviewed(visitor,'purchase_terms',approval), h=reviewed(endpoint,'handoff',packet.handoff);
    const binding={lot,recipient,buyer:visitor.signer,seller,document:digest(doc),terms:doc.value.terms,item:doc.value.item,
        product:doc.value.product,quantity:1,unit:'1 kg bag',rule:digest(rule),ceiling_minor:300,quote:digest(q),receiver:digest(receiver)};
    const transfer=digest({seller,recipient,lot,approval:digest(approval)});
    fields(m,binding);fields(h,{...binding,transfer,approval:digest(approval)});
    assert(Math.max(dest.issued,read.checked)<=m.issued&&m.until<=Math.min(doc.value.until,dest.until));
    assert(m.issued<=h.issued&&h.issued<m.until&&h.until<=h.issued+7200);
    const id=digest({recipient,transfer}), hash=digest(packet);
    const join=signed(cook,x.join,'pickup.join.v01',instant(x.join.value.at));
    same(join,{id,packet:hash,at:join.at,anchor:digest({buyer:visitor.signer,seller,rule})});
    eq(cut.receiptKey,id);eq(cut.handoff,hash);assert(join.at*1000<=cut.at);
    same(cut.closed.map(a=>a.code),Array(3).fill('ECONNREFUSED'));
    const notes=['Dry bag, intact packaging.','The bag is wet.','Visual inspection completed.','Visual inspection completed.'];
    same(forks.map(f=>f.run),['one','two','three','four']);
    for(const [i,f] of forks.entries()){
        eq(f.stock,cut.stock);assert(f.at>=cut.at);same(f.dials,[]);same(f.monitor,[[],[]]);
        const {input,entry,permit}=f, choice=i%2===0?'ACCEPT':'REFUSE', delta=Number(choice==='ACCEPT');
        const scope=reviewed(cook,'cook_scope',permit);
        fields(scope,{cook:recipient,id,packet:hash,allow:['ACCEPT','REFUSE'],installation:dest.installation});
        assert(h.issued<=scope.issued&&scope.until<=h.until);
        const obs=signed(cook,f.observation,'pickup.observation.v01',instant(f.observation.value.at));
        fields(obs,{id,permit:digest(permit),text:notes[i]});
        same(input,{id,permit:digest(permit),observation:digest(f.observation),choice,reason:input.reason});
        if(!delta)assert(input.reason.trim());
        const result=reviewed(cook,'disposition',entry.receipt);
        fields(result,{installation:dest.installation,owner:dest.owner,cook:recipient,id,packet:hash,transfer,lot,
            choice,reason:input.reason,input:digest(input),observation:input.observation,sequence:1,before:0,delta,after:delta});
        eq(entry.receipt.review.input.permission_state.permission_ref,'owner:pickup:'+input.permit);
        assert(scope.issued<=obs.at&&obs.at<=result.issued&&result.until<=scope.until);
        fields(entry,{seq:1,id,delta,received:delta,digest:digest(entry.receipt)});
        fields(f.before,{id,transfer,lot,receipt:null,total:0,permission:null,document:digest(doc),price:245});
        eq(f.home.total,delta,'M2 stock from signed disposition');
        same(f.home,{...f.before,total:delta,receipt:entry.digest});
        same(f.cold,f.home,'reopened kitchen receipt');
    }
    console.log('M2   WG-18 · same transfer · alternative stock totals',forks.map(f=>f.cold.total).join('/'),transfer);
}
function select(lines){
    const eligible=lines.filter(l=>!l.reasons.length).sort((a,b)=>a.price_minor-b.price_minor);
    const winners=eligible.filter(l=>l.price_minor===eligible[0].price_minor).map(l=>l.seller).sort();
    return {lowest:winners,status:['NO_ELIGIBLE','LOWEST_COST','TIE'][winners.length]};
}
function choice(x,limit){
    const {journal,comparisons,snapshot}=x, dir=journal[1].card, pub=snapshot.authority.issuer;
    same(x.history,{active_services:0,workers:[],sockets:[]});hex(snapshot.before);eq(snapshot.before,snapshot.after);
    const inventory=new Map();
    for(const [a,b] of x.stock){
        same(a,b,'unchanged listing and supply');
        fields(a,{reserved:0,reserve_signer:null,available:a.document.value.available,signer:a.document.value.issuer,revision:a.document.value.revision});
        inventory.set(digest(a.document),a);
    }
    eq(inventory.size,4);eq(new Set(x.stock.map(([s])=>s.signer)).size,2);
    const required={issuer:pub,attribute:'Retail'};
    const reads=new Map(),seen=new Set(),reports={};
    let rule, src, q, opened, exact, prior=1n, nr=0,nq=0,ni=0,visitor;
    const names=['both','reverse','repeat','ineligible','unconfirmed','low','tie','incomplete','legacy'];
    same(comparisons.map(r=>r.name),names);
    for(const row of journal){
        hex(row.id,32);fresh(seen,row.id);same(row.owner,journal[0].owner);
        const prev=prior;
        order(prev,row.at_ns);prior=row.at_ns;
        if(row.kind==='KITCHEN'){
            rule=row;nr++;
            const spec={...baseRule,ceiling_minor:nr===2?250:500};
            if(nr<4)Object.assign(spec,{profile:'green.kitchen_comparison.v02',supplier:required});
            same(row.policy,spec);
        }else if(row.kind==='SOURCE'){
            src=row;fields(src,{action:'SEARCH',card:dir});
            same(search(dir,src.proof,[]),[]);
            order(rule.at_ns,src.proof.started_ns,src.proof.ended_ns,row.at_ns);
        }else if(row.kind==='SEARCH'){
            q=row;exact=[];nq++;
            fields(q,{...publicQuestion,scope:src.id,directory:dir,kitchen:rule.id,kitchen_sha256:digest(rule)});
            query(q,['flour']);eq(q.matches.length,2);
            order(src.at_ns,q.proof.started_ns);
        }else if(row.kind==='OPEN'){
            opened=row;visitor??=opened.data.card;same(opened.data.card,visitor);
            eq(digest(opened.listing),q.matches[exact.length]);
        }else if(row.kind==='READ'){
            const {input,item,got}=quote(q,opened,row);
            fields(item.terms,commonTerms);eq(item.product,'Wheat flour');
            const stock=inventory.get(item.document);
            same(stock.document,got.document);same(stock.listing,opened.listing);
            same(only(x.offers.filter(z=>z.request.value.case===opened.case)),
                {offer:got.offer,request:opened.data.request,listing:opened.listing,card:visitor,native:null});
            exact.push(row.id);reads.set(row.id,{input,item});
        }else{
            eq(row.kind,'COMPARISON');
            const report=comparisons[ni++],label=report.name;
            eq(report.id,row.id);
            const t=row.checked_ns, rules=rule.policy, qualified=!!rules.supplier;
            order(prev,t,row.at_ns);assert(sec(t)<src.until);
            eq(exact.length,2);
            const submitted=label==='reverse'?exact.toReversed():label==='repeat'?[exact[1],exact[0],exact[1]]:exact;
            same(row.reads,exact.toSorted());
            if(qualified){same(row.submitted,submitted);same(row.required,required);}
            else assert(!('statements' in row));
            const orderIds=qualified?[...new Set(submitted)]:row.reads;
            same(row.inputs,orderIds.map(id=>reads.get(id).input));
            const lines=[];
            for(const id of orderIds){
                const {input,item}=reads.get(id);
                const reasons=[];
                const result={...item,reasons};
                if(item.schema!==allInSchema||item.terms.basis!==allIn)reasons.push('ALL_IN_NOT_CONFIRMED');
                if(item.price_minor>rules.ceiling_minor)reasons.push('ABOVE_LIMIT');
                assert(item.issued<=sec(t)&&BigInt(item.until)*ns-t>=BigInt(rules.min_seconds)*ns);
                assert(item.available>=rules.quantity);
                if(qualified){
                    const proof=row.statements[id];
                    if(!proof){result.supplier=null;reasons.push('SUPPLIER_UNCONFIRMED');}
                    else{
                        const v=attested(proof,pub);
                        same(v,{schema:'green.kitchen_attribute_binding.v01',rule:rule.id,search:q.id,
                            read:id,quote:item.quote,document:item.document,credential:v.credential});
                        const att=attested(v.credential,pub);
                        same(att,{schema:'green.supplier_attribute.v01',subject:item.seller,issuer:pub,
                            attribute:att.attribute,issued:att.issued,until:att.until});
                        assert(att.issued>=sec(input.at_ns)&&att.issued<=sec(t)&&att.until===att.issued+3600);
                        assert(BigInt(att.until)*ns-t>=BigInt(rules.min_seconds)*ns);
                        assert(['Retail','Wholesale'].includes(att.attribute));
                        if(att.attribute!==rules.supplier.attribute)reasons.push('SUPPLIER_ATTRIBUTE_MISMATCH');
                        const {schema,...fact}=att;
                        result.supplier={...fact,sha256:digest(proof)};
                    }
                }
                lines.push(result);
            }
            if(!qualified)lines.sort((a,b)=>a.seller.localeCompare(b.seller,'en'));
            else eq(Object.keys(row.statements).length,lines.filter(l=>l.supplier).length);
            same(select(lines),{lowest:row.lowest,status:row.status},'recalculated ranking '+label);
            fields(row,{historical:true,rule:rule.id,rule_sha256:digest(rule),search:q.id,search_sha256:digest(q),
                directory:dir.signer,scope:src.id,scope_sha256:digest(src),candidates:lines,
                ...readOnly,coverage:'AMONG_OFFERS_RECEIVED',listed:2,authority:publicOnly});
            eq(report.coldDigest,digest(row),'reopened comparison');
            for(const trace of [report.trace,report.coldTrace]){
                const ranking=only(trace.filter(e=>e.call==='rank'));
                same(ranking.rows,lines.map(l=>({seller:l.seller,price:l.price_minor,read:l.read,reasons:l.reasons})));
                eq(trace.filter(e=>e.call==='attribute').length,qualified?Object.keys(row.statements).length:0);
                assert(!trace.some(e=>e.call==='request'||e.call==='decision'));
            }
            reports[label]=row;
            if(limit!==undefined&&['both','ineligible','unconfirmed'].includes(label)){
                const trial=lines.map(l=>({...l,reasons:[...l.reasons.filter(r=>r!=='ABOVE_LIMIT'),
                    ...(l.price_minor>limit?['ABOVE_LIMIT']:[])]}));
                const {lowest,status}=select(trial);
                console.log('     hypothetical cap',limit,label,status,trial.filter(l=>lowest.includes(l.seller)).map(l=>l.owner));
            }
        }
    }
    same([nr,nq,reads.size,x.offers.length,ni],[4,6,12,12,9]);
    const {both,reverse,repeat,ineligible,unconfirmed}=reports;
    const docs=row=>row.candidates.map(l=>l.document).sort();
    for(const r of [reverse,repeat,ineligible,unconfirmed]){
        same(docs(r),docs(both));eq(r.rule,both.rule);
    }
    same(both.lowest,reverse.lowest);same(both.lowest,repeat.lowest);
    const short=row=>row.lowest.map(id=>only(row.candidates.filter(c=>c.seller===id)).price_minor);
    same(names.map(n=>short(reports[n])),[[365],[365],[365],[425],[425],[],[365,365],[365],[365]]);
    const cheap=r=>only(r.candidates.filter(l=>l.price_minor===365));
    eq(cheap(both).supplier.attribute,'Retail');
    eq(cheap(ineligible).supplier.attribute,'Wholesale');
    eq(cheap(unconfirmed).supplier,null);
    const full=row=>row.candidates.map(c=>[c.terms.basis,c.owner,c.seller,c.price_minor,c.available,c.revision]);
    same(full(ineligible),full(both));same(full(unconfirmed),full(both));
    eq(only(ineligible.candidates.filter(c=>c.price_minor===425)).supplier.attribute,'Retail');
    assert(ineligible.search!==both.search);eq(unconfirmed.search,ineligible.search);
    console.log('M3   12 quotes · 9 historical comparisons · prices in cents',names.map(k=>short(reports[k]).join('+')||'none').join('/'));
}

function visits(name,x,pattern,term){
    const dir=x.before[0].directory, docs=new Set(), buyers=new Set(), quotes=new Set(), sellers=new Set(), sightings=[];
    for(const [key,counts] of Object.entries(pattern)){
        const rows=x[key];let q,o;const localCounts=[];
        for(const row of rows){
            if(row.kind==='SEARCH'){
                query(row,[term]);same(row.directory,dir);q=row;
                localCounts.push(q.matches.length);
                sightings.push(q);
            } else if(row.kind==='OPEN') o=row;
            else{
                const {input,item}=quote(q,o,row);
                fresh(quotes,input.quote);buyers.add(input.buyer);sellers.add(input.seller);docs.add(item.document);
                if(term==='tulips')fields(item,{price_minor:575,available:12});
                else fields(item,item.owner.startsWith('South Mill ')?{price_minor:616,available:31}:{price_minor:425,available:13});
            }
        }
        same(localCounts,counts);
    }
    sightings.sort((a,b)=>a.at_ns<b.at_ns?-1:1);
    const counts=sightings.map(q=>q.matches.length);
    same(counts,term==='wheat'?[0,2,2,1,1,0]:[0,1,1,0]);
    same([quotes.size,docs.size,buyers.size,sellers.size],term==='wheat'?[5,2,3,2]:[2,1,2,1]);
    console.log(name,'  directory results',counts.join('/'),'· distinct replies',quotes.size);
}
const args=process.argv.slice(2);
assert(!args.length||args.length===2&&args[0]==='--ceiling'&&/^([1-9][0-9]{0,4}|100000)$/.test(args[1]),'usage: node verify.mjs [--ceiling CENTS]');
move(load('move'));
handoff(load('handoff'));
choice(load('choice'),args.length?Number(args[1]):undefined);
visits('Wheat',load('field-mills'),{before:[0],first:[2,1,0],second:[2],late:[1]},'wheat');
visits('Tulips',load('field-flowers'),{before:[0],first:[1],late:[1],after:[0]},'tulips');
eq(digest([...anchors].sort()),'9a6f4129eaf86bc1794acb36a5c8905206e24769d956b4321d8e4cdcec463ab5','archive key set');
same([signatures.size,statements.size,nonces.size],[156,21,77]);
// Check the selected edition after semantic checks, including the text and observer notes.
const edition=Object.fromEntries(Object.entries(manifest).filter(([k])=>k!=='verify.mjs'));
eq(digest(edition),'79226292d2750eece9a1ad1612185ea2d21c3728d0d2d584a434ce804e9f2b32','edition fingerprint');
console.log('Verified',signatures.size,'distinct RSA envelopes and',statements.size,'Ed25519 statements ·',nonces.size,'exchanges');
