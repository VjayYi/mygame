import assert from 'node:assert/strict';
const url='http://127.0.0.1:18763/api/';
async function send(route,body,key=''){const r=await fetch(url+route,{method:'POST',headers:{'Content-Type':'application/json',Authorization:key},body:JSON.stringify(body)});return [r.status,await r.json()]}
const [status,session]=await send('login',{Op:'guest'}); assert.equal(status,200);
const a=(Op,Value='')=>send('action',{Op,Value},session.token);
const [,first]=await a('first');const [,start]=await a('name','春草试玩宗');assert.equal(start.Garden.Seeds,3);
assert.equal((await a('gardenAssign',first.Students[0].ID))[0],200);
const results=await Promise.all([a('gardenSow','1'),a('gardenSow','1')]);assert.deepEqual(results.map(r=>r[0]).sort(),[200,409]);
const [,restored]=await a('state');assert.ok(restored.Garden.Ready>0);assert.equal(restored.Garden.Seeds,2);
const boosts=await Promise.all([a('gardenBoost','1'),a('gardenBoost','1')]);assert.deepEqual(boosts.map(r=>r[0]).sort(),[200,409]);const [,end]=await a('state');assert.equal(end.Garden.Herbs,3);assert.equal(end.Garden.Ready,0);assert.equal(end.Garden.Boosts,0);console.log('PASS: assign, concurrent sow/boost, persisted active crop and inventory');
