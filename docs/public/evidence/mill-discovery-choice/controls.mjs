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
const row=JSON.parse(read(join(src,'evidence/choice.json'))).journal.find(r=>r.kind==='COMPARISON');
const wrong=row.candidates.find(c=>!row.lowest.includes(c.seller)).seller;
const visitor=JSON.parse(read(join(src,'evidence/move.json'))).confirmed[3].data.request.signature;
const homeView=JSON.parse(read(join(src,'evidence/handoff.json'))).forks[1].home;
const tests=[
    ['move','"reachability":"NOT_TESTED"','"reachability":"TESTED"','M1 address observation'],
    ['handoff',JSON.stringify(homeView),JSON.stringify({...homeView,total:1}),'M2 stock from signed disposition'],
    ['choice','"lowest":'+JSON.stringify(row.lowest),'"lowest":'+JSON.stringify([wrong]),'recalculated ranking both'],
    ['move',visitor,(visitor[0]==='f'?'a':'f')+visitor.slice(1),'AssertionError [ERR_ASSERTION]: signature']
];
for(const [name,from,to,reason] of tests){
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
        const altered=original.replaceAll(from,to);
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
