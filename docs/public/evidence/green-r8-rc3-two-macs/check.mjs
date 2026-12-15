/** Arithmetic check only. This file does not verify signatures or contact a service. */
import fs from 'node:fs';
import assert from 'node:assert/strict';
const d=JSON.parse(fs.readFileSync(new URL('./observations.json',import.meta.url),'utf8'));
const a=d.relative_us;
assert.equal(a.role_start_floor.length,3);
assert.equal(a.role_end_floor.length,3);
assert(0<a.shop_received && a.shop_received<a.shop_finished && a.shop_finished<a.case_saved);
for(let i=0;i<3;i++){
  assert(a.shop_finished<a.role_start_floor[i]);
  assert(a.role_start_floor[i]<=a.role_end_floor[i]);
  assert(a.role_end_floor[i]+1000000<=a.case_saved);
}
assert.equal(a.shop_finished-a.shop_received,58398);
assert.equal(Math.min(...a.role_start_floor)-a.shop_finished,1361740);
assert.equal(d.rows.length,6);
const scenarios=new Set();
for(const r of d.rows){
  const price=d.price_cents, bags=d.per_cafe;
  const feasible=Array.from({length:d.cafes+1},(_,i)=>i).filter(n=>n*bags<=d.stock-d.reserve-r.damaged && n*bags*price<=r.budget_cents);
  const n=feasible.at(-1);
  assert([0,1].includes(r.damaged)&&[45000,50000,65000].includes(r.budget_cents));
  scenarios.add([r.damaged,r.budget_cents].join('/'));
  assert.deepEqual([r.served,r.spent_cents,r.remaining_cents],[n,n*bags*price,r.budget_cents-n*bags*price]);
}
assert.equal(scenarios.size,6);
console.log('6/6 arithmetic rows matched. Shop inside case, before first role. Minimum gap in microseconds:',Math.min(...a.role_start_floor)-a.shop_finished);
