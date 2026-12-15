/**
 * Offline arithmetic and control checks for the adjoining index.html.
 * Run only from a trusted copy. Node's vm is used for script loading, not isolation.
 */
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import assert from 'node:assert/strict';

const page = readFileSync(new URL('./index.html', import.meta.url), 'utf8');
function readScript(id) {
  const tag = '<script id="' + id + '">';
  assert.equal(page.split(tag).length, 2);
  return page.split(tag)[1].split('</script>')[0];
}
const script = readScript('calculator');
const calculate = runInNewContext(script + '\ncalculate');
assert.equal(typeof calculate, 'function');

// Independent calculation in nanograms. Enumerate a stack until its first
// violation, then allocate one box at a time by subtracting the remaining count.
function reference(n, g) {
  const sheetAreaMM2 = 210n * 297n;
  const paperNG = 60n * sheetAreaMM2 * BigInt(g) * 1000n;
  const unitNG = 110n * 1_000_000_000n + paperNG;
  const tareNG = 400_000_000_000n;
  const limitNG = 12_000_000_000_000n;
  let capacity = 0;
  while ((capacity+1)*10 <= 200 && unitNG*BigInt(capacity+1) + tareNG <= limitNG) {
    capacity++;
  }
  assert.ok(capacity>0);
  const loads = [];
  let grossNG = 0n;
  for (let left = n; left > 0;) {
    const load = Math.min(capacity, left);
    loads.push(load);
    left -= load;
    const weight = BigInt(load) * unitNG + tareNG;
    assert.ok(weight <= limitNG);
    grossNG += weight;
  }
  let kg = 0;
  while (BigInt(kg)*1_000_000_000_000n < grossNG) kg++;
  const boxes = loads.length;
  const palletCents = boxes >= 9 ? 23300 : 0;
  const freightCents = 700 + 500*boxes + 100*kg + palletCents;
  const totalCents = n*1000 + freightCents;
  assert.equal(grossNG % 100000n,0n);
  return {unit:Number(unitNG/100000n), capacity, boxes, last:loads.at(-1), loads,
          gross:Number(grossNG/100000n), kg, pallet:palletCents/100,
          freight:freightCents/100, print:n*10, total:totalCents/100, margin:(180000-totalCents)/100};
}

// Reconstruct the faulty exact-fill rule. This control counts its consequences,
// and does not execute a historical binary or verify a signed training receipt.
let rows = 0, exact = 0, flawedFailures = 0, maxBoxes = 0;
for (let g=130;g<=179;g++) {
  for (let n=1;n<=160;n++) {
    const answer = reference(n,g);
    const actual = JSON.parse(JSON.stringify(calculate(n,g)));
    assert.deepEqual(actual,answer,'Packing or tariff mismatch at '+n+' copies and '+g+' g/m²');
    const flawedBoxes = Math.floor(n/answer.capacity)+1;
    const flawedLast = n%answer.capacity;
    const mismatch = flawedBoxes !== answer.boxes || flawedLast !== answer.last;
    assert.equal(mismatch, answer.last === answer.capacity);
    exact += Number(answer.last === answer.capacity);
    flawedFailures += Number(mismatch);
    rows++;
    maxBoxes = Math.max(maxBoxes,answer.boxes);
  }
}
assert.equal(rows,8000);
assert.equal(exact,466);
assert.equal(flawedFailures,466);
assert.equal(maxBoxes,12);
for (const pair of [[0,130],[161,130],[10,129],[12,180],[5.5,130],[1,130.1],['1',130],[1,NaN]]) {
  assert.throws(()=>calculate(...pair),{name:'RangeError'});
}

// Recorded R8E inputs, followed by two hypothetical tariff-edge inputs.
const points = [
  [150,130,19,17,8,926729000,140,1640,160],
  [150,150,17,14,9,1042995000,390,1890,-90],
  [130,150,17,11,8,904729000,138,1438,362],
  [150,133,19,17,8,943568900,142,1642,158],
  [150,134,18,6,9,953182200,381,1881,-81]
];
for (const [n,g,...answer] of points) {
  const q=calculate(n,g);
  assert.deepEqual([q.capacity,q.last,q.boxes,q.gross,q.freight,q.total,q.margin],answer);
}
assert.equal(points[1][7]-points[0][7],250);
assert.equal(points[4][7]-points[3][7],239);
assert.equal(1800-calculate(130,150).print-188,312);

// A small DOM double exercises callbacks and visible labels. No browser starts.
function element() {
  const classes = new Set();
  return {
    textContent:'', dataset:{}, attrs:{}, handlers:{}, children:[],
    style:{setProperty(k,v){this[k]=v;}},
    classList:{add(k){classes.add(k);},toggle(k,yes){if(yes)classes.add(k);else classes.delete(k);},contains(k){return classes.has(k);}},
    addEventListener(k,fn){this.handlers[k]=fn;},
    setAttribute(k,v){this.attrs[k]=v;},
    append(child){this.children.push(child);},
    replaceChildren(){this.children=[];}
  };
}
const ids = [...page.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
assert.equal(new Set(ids).size,ids.length);
const idsToNodes = Object.fromEntries(ids.map(key=>[key,element()]));
const buttons = [...page.matchAll(/<button [^>]*data-n="(\d+)" data-g="(\d+)"[^>]*>/g)].map(m=>Object.assign(element(),{dataset:{n:m[1],g:m[2]}}));
assert.equal(buttons.length,points.length);
for (const m of page.matchAll(/<input [^>]*id="([^"]+)"[^>]*value="(\d+)"[^>]*>/g)) idsToNodes[m[1]].value=m[2];
const document={getElementById:id=>idsToNodes[id],querySelectorAll:()=>buttons,createElement:()=>element()};
runInNewContext(script+'\n'+readScript('display'),{document});
assert.equal(idsToNodes.state.textContent,'Recorded V1 inputs · recalculated');
for (const [i,b] of buttons.entries()) {
  b.handlers.click();
  const [n,g,,,count,,,total,margin]=points[i];
  assert.equal(+idsToNodes.copies.value,n);
  assert.equal(+idsToNodes.paper.value,g);
  assert.equal(idsToNodes.cartons.children.length,12);
  assert.equal(idsToNodes.cartons.children.filter(c=>c.classList.contains('used')).length,count);
  assert.equal(idsToNodes.amount.textContent,'€'+total.toLocaleString('en-IE'));
  assert.equal(idsToNodes.margin.classList.contains('over'),margin<0);
  assert.equal(idsToNodes.state.textContent.startsWith('Recorded'),i<3);
  assert.equal(buttons.filter(b=>b.attrs['aria-pressed']==='true').length,1);
}
idsToNodes.copies.value='1';
idsToNodes.copies.handlers.input();
assert.equal(idsToNodes.packing.textContent,'One album fits in one box.');
idsToNodes.paper.value='130';
idsToNodes.paper.handlers.input();
assert.equal(idsToNodes.amount.textContent,'€23');
assert.equal(idsToNodes.state.textContent,'Hypothetical estimate');
console.log(JSON.stringify({
  status:'PASS', rows, calculatorMismatches:0, exactFullCartons:exact,
  simulatedExactFillBugFailures:flawedFailures, recordedR8EQuotes:points.slice(0,3).map(r=>r[7]),
  hypothetical133to134ChangeEUR:239, invalidInputsRejected:8,
  buttonsCheckedWithSimulatedDOM:buttons.length, browserLaunched:false,
  signedEvidenceChecked:false
},null,2));
