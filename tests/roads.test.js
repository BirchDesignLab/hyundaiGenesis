"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const {roadWorld,streetLabels,pixelContrast}=require("../scripts/gen4lab/map.js");
const remap=[0,1,2,3,5,5,5,8,8];
function sample(){
  const groups=Array.from({length:8},()=>[]);
  groups[2]=[[200,0,200,100],[600,400,800,100]];
  groups[4]=[[0,0,600,600]];
  groups[6]=[[100,800,0,0]];
  groups[7]=[[200,200,600,600]];
  return {groups,grid:400,views:[["Example",400,200]],aspect:2};
}

test("display classes share the controller's key while keeping their own paths",()=>{
  const {scene,labels,html}=roadWorld(sample(),remap);
  assert.deepEqual(scene,{class8:["2/0008",0],class5:["2/0005",0],class2:["2/0002",0],ground:["1/1411",0]});
  assert.equal(labels.class5,"Classes 4, 6");
  assert.equal((html.match(/data-layer="class5"/g)||[]).length,2);
  assert.equal((html.match(/data-layer="class5Shadow"/g)||[]).length,2);
  assert.ok(html.indexOf("class2")<html.indexOf("class8"));
});
test("camera and roads use the same aspect correction and separate subpaths",()=>{
  const {html,views,height}=roadWorld(sample(),remap);
  assert.deepEqual(views,[{name:"Example",x:400,y:100}]);
  assert.equal(height,400);
  assert.ok(html.includes('d="M200 0 200 50M600 200 800 50"'));
  assert.ok(html.includes('vector-effect="non-scaling-stroke"'));
});

test("area keys resolve by table and draw before the road strokes",()=>{
  const data=sample(),ring=[[0,0,200,100,100,50,0,0]];
  data.areas=[[0x12,0x7130,ring],[0x21,0x2110,ring],[0x22,0x6110,ring],[0x22,0xffff,ring]];
  const book={"1/7130":[],"0/2110":[],"1/6110":[],"12/6110":[]};
  const {html,scene,counts,skipped}=roadWorld(data,remap,book);
  assert.deepEqual(counts,{land:1,water:1,buildings:1});
  assert.equal(skipped,1);
  assert.deepEqual(scene.area1_6110,["1/6110",0]);
  assert.deepEqual(scene.area0_2110,["0/2110",0]);
  assert.ok(html.includes('d="M0 0 200 50 100 25 0 0Z"'));
  assert.ok(html.indexOf("area1_6110")<html.indexOf("class2"));
});

test("same name with two display classes has separate results and no inline markup",()=>{
  const data=sample();
  data.names=data.groups.map(paths=>paths.map(()=>"<g>"));
  const {html,streets,scene}=roadWorld(data,remap);
  assert.equal(streets.length,4);
  assert.deepEqual(streets.map(s=>s.rank),[7,6,4,2]);
  assert.equal(streets[3].paths.length,2);
  assert.equal(streets[1].layer,streets[2].layer);
  assert.equal(html.includes("<g>"),false);
  assert.deepEqual(scene.streetNames,["7/2100",0]);
});

test("label layout respects visibility, viewport, length, collisions and duplicates",()=>{
  const a={name:"North",x:100,y:50,length:90,angle:Math.PI,rank:6,layer:"class5"};
  const inputs=[{...a,layer:"class2",name:"Hidden"},a,{...a,x:300},
    {...a,x:110,name:"Overlap"},{...a,y:2,name:"Edge"},{...a,x:222,length:8,name:"Short"},
    {...a,x:240,y:110,name:"East",angle:Math.PI/2}];
  const box={left:0,top:0,width:400,height:180,scale:1};
  const labels=streetLabels(inputs,box,layer=>layer!=="class2",()=>42);
  assert.deepEqual(labels.map(s=>s.name),["North","East"]);
  assert.equal(labels[0].angle,0);
  assert.equal(labels[1].x,254);
});

test("visible pen samples compare each map with its own opaque background",()=>{
  const pixel=(n,alpha=255)=>[n,n,n,alpha];
  const mask=[...pixel(255),...pixel(255),...pixel(254),...pixel(255)];
  const road=Array(4).fill(pixel(0)).flat();
  const base=[...pixel(0),...pixel(255),...pixel(0),...pixel(0,0)];
  const editBase=Array(4).fill(pixel(255)).flat();
  const change=[...pixel(0),...pixel(255),...pixel(0),...pixel(0)];
  assert.deepEqual(pixelContrast(mask,road,base,change,editBase),
    {count:2,better:1,worse:1,stock:11,edited:11});
  assert.deepEqual(pixelContrast(pixel(0),road,base,change,editBase),
    {count:0,better:0,worse:0,stock:null,edited:null});
  assert.equal(pixelContrast(mask,road,base,road,base).better,0);
});
