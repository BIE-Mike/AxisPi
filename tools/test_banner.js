const assert=require('node:assert/strict');
const render=new Function('msg','flow',require('../runtime/flows.json').find(n=>n.id==='a7').func);
const d={ts:Date.now(),cameras:[],events:[],discovered:[]};
const page=()=>render({}, {get:k=>k==='latest'?d:null});
assert(!page().payload.includes('<dialog'));
d.discovered=[{mac:'020000000099',ip:'192.0.2.99'}];
for(let n=0;n<3;n++){
 const html=page().payload;
 assert(html.includes('New AXIS camera detected'));
 assert(html.includes('href="/cameras/discover">Review and adopt'));
 assert(!html.includes('<dialog')&&!html.includes('showModal'));
}
d.discovered.push({mac:'020000000098',ip:'192.0.2.98'});
assert(page().payload.includes('2 new AXIS cameras detected'));
d.ts=0;assert(!page().payload.includes('Review and adopt'));
d.ts=Date.now();d.discovered=[];assert(!page().payload.includes('Review and adopt'));
console.log('PASS persistent banner, discovery link, multiple cameras and clearing');
