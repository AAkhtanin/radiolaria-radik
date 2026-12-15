// Run only the trusted reader and change data in disposable sibling-free copies.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdtempSync,copyFileSync,rmSync,mkdirSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
const src=dirname(fileURLToPath(import.meta.url));
const read=p=>readFileSync(p,'utf8');
function run(cwd){
    const result=spawnSync(process.execPath,['verify.mjs'],{cwd,encoding:'utf8'});
    if(result.error)throw result.error;
    assert(!result.signal);
    return result;
}
function check(){
    const res=run(src);
    assert.equal(res.status,0,res.stderr);
}
check();
// Keep integer nanoseconds exact during the isolated mutations.
const parse=t=>JSON.parse(t,(_,v,c)=>typeof v==='number'&&!Number.isSafeInteger(v)?BigInt(c.source):v);
const raw=x=>typeof x==='bigint'?String(x):x===null||typeof x!=='object'?
    JSON.stringify(x).replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0')):
    Array.isArray(x)?'['+x.map(raw).join(',')+']':'{'+Object.keys(x).sort().map(k=>raw(k)+':'+raw(x[k])).join(',')+'}';
const fromEvidence=name=>parse(read(join(src,'evidence',name+'.json')));
const {references}=fromEvidence('plan');
const other=fromEvidence('move').confirmed.at(-1).proof.reply;
const tests=[
    ['observations',xs=>{xs.find(x=>x.matches===null).matches=0},'product match count requires a verified product reply'],
    ['trials',xs=>{xs.find(x=>x.comparison==='CONFLICT').received.reference=references[0].fingerprint},'reference provenance'],
    ['observations',xs=>{xs.flatMap(x=>x.requests).find(x=>x.purpose==='IDENTITY_PROBE').purpose='FIRST_PRODUCT'},'physical request purpose and proof'],
    ['peers',p=>{p.timeline.find(x=>x.tag==='WITHDRAW_BEGIN').at=p.timeline.find(x=>x.label==='buyer-3'&&x.tag==='ready').at},'withdrawal must follow the third observation'],
    ['trials',xs=>{delete xs.find(x=>x.read_return).final.discovery.events.find(x=>x.kind==='OPEN').confirmed},'OPEN must contain a freshness proof'],
    ['trials',xs=>{xs.find(x=>x.read_return).final.discovery.events.find(x=>x.kind==='READ').proof.reply=other},'supplier reply belongs to another request']
];
for(const [name,mutate,reason] of tests){
    const home=mkdtempSync(join(tmpdir(),'mill-check-'));
    try{
        const inventory=JSON.parse(read(join(src,'manifest.json')));
        for(const f of Object.keys(inventory)){
            assert(/^[\w.-]+(\/[\w.-]+)*$/.test(f)&&!f.includes('..'));
            mkdirSync(dirname(join(home,f)),{recursive:true});
            copyFileSync(join(src,f),join(home,f));
        }
        const file='evidence/'+name+'.json';
        const original=read(join(home,file));
        const copy=parse(original);
        mutate(copy);
        const altered=raw(copy)+'\n';
        assert.notEqual(original,altered);
        writeFileSync(join(home,file),altered);
        inventory[file]={bytes:Buffer.byteLength(altered),sha256:createHash('sha256').update(altered).digest('hex')};
        writeFileSync(join(home,'manifest.json'),JSON.stringify(inventory,null,2)+'\n');
        const res=run(home);
        assert(res.status===1&&res.stderr.includes(reason),res.stderr);
        console.log('Rejected resealed copy ·',reason);
    }finally{
        rmSync(home,{recursive:true,force:true});
    }
}
check();
console.log('Original still verifies.');
