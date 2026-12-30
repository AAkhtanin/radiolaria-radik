"use strict";
const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('assert');
const dir=process.argv[2]||path.join(__dirname,'lab'),cards={};
for(const src of fs.readdirSync(dir).filter(s=>s.endsWith('.html'))){
 const text=fs.readFileSync(path.join(dir,src),'utf8'), code=text.split('<script>')[1].split('</script>')[0];
 new vm.Script(code);
 if(src==='index.html'){
   const block=code.slice(code.indexOf('const records='),code.indexOf('const scenes='));
   vm.runInNewContext(block,{register:c=>{cards[c.id]=c}});
 }
}
const checks=[],cart=arr=>arr.reduce((a,b)=>a.flatMap(x=>b.map(y=>[...x,y])),[[]]);
for(const c of Object.values(cards)){
 let keys=c.controls.map(x=>x.name);
 let vv=cart(c.controls.map(x=>x.options.map(y=>y[0])));
 for(const row of vv){
   const v=Object.fromEntries(row.map((r,i)=>[keys[i],r])),out=c.compute(v);
   for(const k of ['why','detail','result'])assert(out[k]&&!/NaN|undefined|Infinity/.test(out[k]));
   if(c.id==='P1'){
     const z=JSON.parse(fs.readFileSync(path.join(dir,'market.json')));
     let x=z.find(r=>String(r.fee)===v.fee&&r.goal===v.goal&&String(r.coverage)===v.coverage);
     assert.strictEqual(x.need,out.state==='Ask for one fact');
     for(const w of x.winners)assert(out.result.includes(w.replace('+',' + ')));
   }
   checks.push([c.id,row,out.result])
 }
 console.log(c.id,vv.length);
}
assert.strictEqual(checks.length,118);
const expect=(id,v,s)=>assert(cards[id].compute(v).result.includes(s));
expect('ZH2',{copies:'119',fact:'kg'},'Ask');expect('ZH3',{end:'36'},'46');expect('D4',{tick:'8',revision:'same',stage:'check'},'Expired');
expect('P1',{fee:'52',coverage:'false',goal:'g4'},'443');expect('P1',{fee:'52',coverage:'true',goal:'g4'},'420');
expect('P1',{fee:'51',coverage:'null',goal:'g4'},'443');expect('P1',{fee:'75',coverage:'null',goal:'price_all'},'Can X');
console.log('CARD_LOGIC_OK',checks.length);
