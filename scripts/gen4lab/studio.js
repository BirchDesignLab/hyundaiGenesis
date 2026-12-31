"use strict";
const $=id=>document.getElementById(id);
const snap=JSON.parse($("snapshot").textContent);
$("snapshot").remove();
const names={SIMPLEWHITE:"Simple White",SIMPLENIGHT:"Simple Night",SIMPLEBROWN:"Simple Brown",SMARTBROWN:"Smart Brown"};
const types=snap.types;
const hex=x=>x.toString(16).padStart(2,"0").toUpperCase();
const address=x=>"0x"+hex(x).padStart(5,"0");
const fmt=x=>x.toLocaleString("en-US");
const bytes=x=>x>=1e9?(x/1e9).toFixed(2)+" GB":x>=1e6?(x/1e6).toFixed(2)+" MB":x>=1000?(x/1000).toFixed(1)+" kB":x+" B";
function el(tag,value,cls){
  const e=document.createElement(tag);
  if(value!==undefined)e.textContent=value;
  if(cls)e.className=cls;
  return e;
}
function button(text,fn,cls){
  const b=el("button",text,cls);b.onclick=fn;return b;
}
function chip(value){
  const s=el("i",undefined,"swatch");s.style.background=value;return s;
}
function props(dl,pairs){
  dl.replaceChildren();
  for(const [key,val] of pairs)dl.append(el("dt",key),el("dd",val));
}
function press(node,value){node.setAttribute("aria-pressed",String(value))}
let timer;
function notice(msg){
  clearTimeout(timer);
  $("status").textContent=msg;$("status").hidden=false;
  timer=setTimeout(()=>$("status").hidden=true,4400);
}

const skins=snap.skins;
const roads=roadWorld(snap.geometry,snap.roadMap,snap.book);
const disabledLayers=new Set();
for(const [i,v] of roads.views.entries())$("place").add(new Option(v.name,i));
$("place").add(new Option("Test town",-1));
let real=location.hash==="#roads"||(!location.hash&&snap.startRoads);
const currentScene=()=>real?roads.scene:snap.scene;
const firstStyle=sk=>sk.styles[Object.values(sk.bindings)[0]];
let level=14;
for(let i=1;i<=17;i++)$("drawLevel").add(new Option(i,i));
function resolveLevel(variants,n){
  return variants.find(([,lo,hi])=>lo<=n&&n<=hi) || variants[0];
}
function bindLevel(sk){
  for(const id of Object.values(sk.bindings||{})){
    const s=sk.styles[id];delete s.layer;s.name=snap.book[s.feature][0];
  }
  sk.bindings={};
  for(const [layer,[feature,slot]] of Object.entries(currentScene())){
    if(real&&disabledLayers.has(roads.overlays[layer]))continue;
    const [,low,high,ids]=resolveLevel(sk.families[feature],level);
    if((layer==="side"||layer==="class2")&&(level<low||level>high))continue;
    const s=sk.styles[ids[slot]];
    sk.bindings[layer]=s.id;
    s.layer=layer;s.name=(real?roads.labels:snap.layers)[layer];
  }
}
function setLevel(n){
  level=n;$("drawLevel").value=n;
  for(const sk of skins)bindLevel(sk);
}
function secondChannel(s){
  if(s.type===2&&s.fields[1].alpha)return 1;
  if(s.layer==="route"||s.layer==="streetNames")return 2;
  return -1;
}
for(const sk of skins){
  sk.data=Uint8Array.from(atob(sk.bytes),c=>c.charCodeAt(0));delete sk.bytes;
  const view=new DataView(sk.data.buffer);
  sk.link=new Map();
  sk.styles=sk.rows.map(([type,index,at,key,slot,match],id)=>{
    const fields=(snap.channels[type]||[]).map(rel=>{
      const pos=at+rel;
      return {pos,before:"#"+[...sk.data.slice(pos,pos+3)].map(hex).join(""),alpha:sk.data[pos+3]};
    });
    const s={id,type,index,at,key,slot,match,fields,name:types[type]||"Type "+type};
    if(type===2){
      // Use a fixed desktop scale so zooming separates parallel carriageways.
      // The actual renderer also applies camera and view parameters.
      s.pen=view.getFloat32(at+8,true);
      s.outline=s.pen+view.getFloat32(at+20,true);
    }
    sk.link.set(match,s);
    return s;
  });
  for(const [feature,variants] of Object.entries(sk.families)){
    for(const [variant,low,high,ids] of variants)for(const id of ids){
      Object.assign(sk.styles[id],{feature,variant,low,high,name:snap.book[feature][0]});
    }
  }
  delete sk.rows;
  const choice=snap.menu.choices.find(r=>r.theme===sk.name);
  const option=new Option(names[sk.name],sk.name);
  option.title="Likely "+(choice?choice.label:"shared night")+" skin";
  $("theme").add(option);
  $("guideTheme").add(new Option(names[sk.name],sk.name));
}
setLevel(level);
let skin=skins[0],selected=firstStyle(skin),channel=0;
let scope="layers",tracing=false,compare=false;
const edits=new Map(),undo=[],redo=[];
const keyFor=(sk,s,c)=>[sk.name,s.id,c].join("/");
const color=(sk,s,c)=>edits.get(keyFor(sk,s,c))??s.fields[c].before;
const value=()=>color(skin,selected,channel);
const field=()=>selected.fields[channel];
const activeKey=()=>keyFor(skin,selected,channel);
const isEdited=s=>s.fields.some((_,i)=>edits.has(keyFor(skin,s,i)));
let painting=null;
function put(key,val){
  if(val===undefined)edits.delete(key);else edits.set(key,val);
}
function applyGroup(group,remember=true){
  const delta=[];
  for(const [key,after] of group){
    const before=edits.get(key);
    if(before!==after){delta.push([key,before,after]);put(key,after)}
  }
  if(delta.length&&remember){
    undo.push(delta);
    if(undo.length>200)undo.shift();
    redo.length=0;
  }
  draw();
}
function change(event,finish){
  const key=activeKey();
  const c=event.toUpperCase();
  if(!painting)painting={key,previous:edits.get(key)};
  put(key,c===field().before?undefined:c);
  if(finish)commit();
  else refreshPaint();
}
function commit(){
  if(!painting)return;
  const {key,previous}=painting;
  painting=null;
  const next=edits.get(key);
  put(key,previous);applyGroup([[key,next]]);
}
function historyStep(from,to,side){
  commit();
  if(!from.length)return;
  const changes=from.pop();
  for(const row of changes)put(row[0],row[side]);
  to.push(changes);
  const [name,id,c]=changes[0][0].split("/");
  const target=skins.find(sk=>sk.name===name);
  if(changes.length===1||target!==skin)select(target.styles[+id],+c,target);
  else draw();
}
function select(s,c=0,sk=skin,fromList=false){
  commit();skin=sk;selected=s;channel=c;
  if(!s.layer&&scope==="layers")scope="all";
  if(scope==="all"&&!fromList){
    $("search").value="";
    if($("kind").value!==String(s.type))$("kind").value="";
  }
  draw();
  const current=$("list").querySelector(".active");
  if(current){
    const parent=$("list").getBoundingClientRect(),box=current.getBoundingClientRect();
    if(box.top<parent.top||box.bottom>parent.bottom)$("list").scrollTop+=box.top-parent.top-50;
  }
}
const preview=installMap(layer=>{
  const base=layer.replace(/Shadow$/,""),s=skin.styles[skin.bindings[base]];
  if(!s)return;
  scope="layers";select(s,base===layer?0:secondChannel(s));
});
function showPlace(index){
  real=index>=0;
  $("place").value=index;
  $("mapNote").textContent=real?"Downloaded map · estimated styling":"Synthetic geometry";
  $("roadStats").hidden=!real;
  $("layerBar").hidden=!real;
  $("clearRoad").hidden=true;
  $("screenSize").hidden=!real;
  preview.show(real?roads:null,index);
}
showPlace(real?roads.views.length-1:-1);
if(real)$("wipe").value=$("map").clientWidth<500?26:32;
function pixelPreview(original){
  press($("screenStock"),original);press($("screenEdited"),!original);
  preview.screen($("pixels"),original);
}
$("screenSize").onclick=()=>{
  commit();
  const title=$("clearRoad").hidden?$("place").selectedOptions[0].text:$("clearRoad").textContent.split(" · ")[0];
  $("screenInfo").textContent=title+" · "+names[skin.name]+" · Level "+level;
  $("contrastResult").textContent="Compare the road pens with the map beneath them.";
  pixelPreview(false);
  $("screenCheck").showModal();
};
$("measureRoads").onclick=()=>{
  const {count,better,worse,stock,edited}=preview.measureRoads();
  $("contrastResult").textContent=count?
    "Median "+stock.toFixed(2)+"∶1 → "+edited.toFixed(2)+"∶1 across "+fmt(count)+" pen pixels. "+
    fmt(better)+" improved, "+fmt(worse)+" declined. Labels and shadows excluded.":
    "No fully covered road pen pixels in this view.";
};
$("screenStock").onclick=()=>pixelPreview(true);
$("screenEdited").onclick=()=>pixelPreview(false);
$("dismissScreen").onclick=()=>$("screenCheck").close();
$("place").onchange=()=>{
  commit();
  showPlace(+$("place").value);
  setLevel(level);
  scope="layers";
  if(selected.layer)select(selected,channel);
  else select(firstStyle(skin));
};
const geometry=snap.geometry;
const distinctNames=new Set(roads.streets.map(s=>s.name));
$("coverage").textContent=fmt(geometry.groups.reduce((n,g)=>n+g.length,0))+" paths · "+
  fmt(Object.values(roads.counts).reduce((a,b)=>a+b,0))+" areas · "+fmt(distinctNames.size)+" road names. "+
  fmt(geometry.joined)+" matched road edge positions, "+fmt(geometry.unmatched)+" unmatched."+
  (roads.skipped?" "+fmt(roads.skipped)+" areas without a matching style.":"");

function clearRoad(){
  preview.locate(null);$("clearRoad").hidden=true;
}
$("clearRoad").onclick=clearRoad;
$("home").addEventListener("click",clearRoad);
for(const b of $("overlays").children){
  const group=b.dataset.set,n=group==="names"?distinctNames.size:roads.counts[group]||0;
  b.disabled=!n;b.title=fmt(n)+" "+b.textContent.toLowerCase()+" in this sample";
  if(!n)press(b,false);
  b.onclick=()=>{
    commit();
    if(disabledLayers.has(group))disabledLayers.delete(group);else disabledLayers.add(group);
    press(b,!disabledLayers.has(group));
    preview.showOverlays(disabledLayers);
    setLevel(level);
    if(!selected.layer&&scope==="layers")select(firstStyle(skin));
    else draw();
  };
}
function findStreet(street){
  $("roadFinder").close();
  if(street.rank===2&&level<14){setLevel(14);notice("Showing class 2 at level 14.")}
  scope="layers";tracing=false;
  select(skin.styles[skin.bindings[street.layer]]);
  preview.locate(street);
  $("clearRoad").textContent=street.name+" · Class "+street.rank+"  ×";
  $("clearRoad").hidden=false;
}
function filterStreets(){
  const q=$("streetQuery").value.trim().toLowerCase(),list=$("streetList");
  const matches=roads.streets.filter(s=>s.name.toLowerCase().includes(q)||q===String(s.rank));
  $("streetCount").textContent=fmt(matches.length)+" name and class pairs in this sample";
  list.replaceChildren(...matches.map(s=>{
    const b=button("",()=>findStreet(s));
    b.append(chip(color(skin,skin.styles[resolveLevel(skin.families[roads.scene[s.layer][0]],level)[3][0]],0)),
      el("span",s.name),el("small","Class "+s.rank+" → "+roads.scene[s.layer][0]));
    return b;
  }));
  list.scrollTop=0;
}
$("findRoad").disabled=!roads.streets.length;
$("findRoad").onclick=()=>{
  commit();$("streetQuery").value="";filterStreets();$("roadFinder").showModal();
};
$("streetQuery").oninput=filterStreets;
$("streetQuery").onkeydown=e=>{if(e.key==="Enter")$("streetList").querySelector("button")?.click()};
$("dismissFinder").onclick=()=>$("roadFinder").close();
function skinStats(){
  if(!real)return;
  let changed=0;
  for(const [key,rgb] of edits){
    const [name,id,c]=key.split("/");
    if(skin.name!==name)continue;
    const {pos}=skin.styles[id].fields[c];
    changed+=toRgb(rgb).filter((v,i)=>skin.data[pos+i]!==v).length;
  }
  $("auditTheme").textContent=names[skin.name]+" · current edits";
  $("audit").textContent=fmt(skin.data.length)+" bytes before and after. "+fmt(changed)+" RGB bytes changed.";
}
function paintMap(){
  const layers=[];
  for(const layer of Object.keys(currentScene())){
    const s=skin.styles[skin.bindings[layer]];
    const paint=(key,c)=>{
      const f=s?.fields[c];
      const width=real&&layer.startsWith("class")?(f?.alpha?(c?s.outline:s.pen):0):undefined;
      layers.push(f?[key,f.before+hex(f.alpha),color(skin,s,c)+hex(f.alpha),width]:[key,"transparent","transparent",width]);
    };
    paint(layer,0);
    if(!s||s.type===2)paint(layer+"Shadow",1);
    else if(secondChannel(s)>=0)paint(layer+"Shadow",secondChannel(s));
  }
  const placed=!!selected.layer&&(channel===0||channel===secondChannel(selected));
  $("trace").disabled=!placed;
  press($("trace"),tracing&&placed);
  preview.update(layers,tracing&&placed?selected.layer+(channel&&selected.layer!=="streetNames"?"Shadow":""):"",compare);
  skinStats();
  const probe=$("probe");
  probe.hidden=placed;
  if(!probe.hidden){
    const swatch=el("i");
    swatch.style.background=value();
    probe.replaceChildren(swatch,el("b","Isolated RGB · "+value()),el("div","No test geometry for this field"));
  }
}

$("kind").add(new Option("All types",""));
for(const t of new Set(skin.styles.map(s=>s.type)))$("kind").add(new Option(t+" · "+(types[t]||"Other"),t));
function styleList(){
  $("filters").hidden=scope!=="all";
  for(const b of $("scope").children)press(b,b.dataset.scope===scope);
  let rows=Object.values(skin.bindings).map(id=>skin.styles[id]);
  if(scope==="all"){
    const q=$("search").value.trim().toLowerCase(),type=$("kind").value;
    rows=skin.styles.filter(s=>(!type||s.type===+type)&&(!q||[s.id,s.name,s.feature,...snap.book[s.feature],s.type+"/"+s.index,address(s.at),
      ...s.fields.flatMap((f,i)=>[color(skin,s,i),f.before,address(f.pos)])].some(v=>String(v).toLowerCase().includes(q))));
  }
  $("styleCount").textContent=fmt(rows.length);
  const frag=document.createDocumentFragment();
  for(const s of rows){
    const active=s===selected,dirty=isEdited(s);
    const b=button("",()=>select(s,0,skin,true),active?"active":"");
    b.dataset.id=s.id;press(b,active);
    const label=scope==="all"?"#"+s.id+" · "+s.name:s.name;
    const ch=active?channel:0;
    b.append(chip(color(skin,s,ch)),el("span",label),el("small",dirty?"●":s.type+"/"+s.index,dirty?"dirty":""));
    b.title=s.feature+" · "+snap.book[s.feature][0]+" · Style "+s.id+" · "+address(s.at);
    frag.append(b);
  }
  if(!rows.length)frag.append(el("p","No matching records."));
  $("list").replaceChildren(frag);
}
function traceBytes(){
  const s=selected,p=field().pos,at=p-4,edited=skin.data.slice(at,at+12);
  for(const [i,f] of s.fields.entries()){
    if(f.pos>=at&&f.pos+3<=at+12)edited.set(toRgb(color(skin,s,i)),f.pos-at);
  }
  $("offset").textContent=address(p)+" – "+address(p+2);
  $("byteRow").replaceChildren(...[...edited].map((v,i)=>{
    const original=skin.data[at+i];
    const part=el("span",hex(v),i>=4&&i<=6?"rgb":i===7?"alpha":"");
    if(v!==original)part.classList.add("changed");
    part.title=address(at+i)+" · "+hex(original)+(original===v?"":" → "+hex(v));return part;
  }));
  const n=toRgb(value()).filter((v,i)=>v!==skin.data[p+i]).length;
  $("byteDelta").textContent=n+" / 3 bytes changed";
}
const toRgb=v=>v.slice(1).match(/../g).map(x=>parseInt(x,16));
const controls=["R","G","B"].map((letter,n)=>{
  const label=el("label",letter,"control"),range=el("input"),num=el("input");
  range.type="range";num.type="number";
  function input(e){
    if(!e.target.value||!e.target.validity.valid)return;
    const v=toRgb(value());v[n]=Number(e.target.value);
    change("#"+v.map(hex).join(""),false);
  }
  for(const control of [range,num]){
    control.min=0;control.max=255;control.step=1;
    control.setAttribute("aria-label",letter+(control===num?" value":" channel"));
    control.oninput=input;
    control.onchange=()=>{commit();refreshPaint()};
  }
  label.append(range,num);$("sliders").append(label);
  return [range,num];
});
function refreshPaint(){
  const c=value(),rgb=toRgb(c);
  $("picker").value=c;$("picker").parentElement.style.background=c;
  $("hex").value=c;$("hex").removeAttribute("aria-invalid");
  $("alpha").textContent=field().alpha+"/255";
  controls.forEach(([range,num],i)=>{
    range.value=num.value=rgb[i];
    const gradient=[0,255].map(v=>{const col=rgb.slice();col[i]=v;return "rgb("+col.join(",")+")"});
    range.style.background="linear-gradient(to right,"+gradient.join(",")+")";
  });
  const swatch=$("list").querySelector(".active .swatch");if(swatch)swatch.style.background=c;
  $("reset").disabled=!edits.has(activeKey());
  $("total").textContent=edits.size;
  $("save").disabled=$("export2").disabled=$("clear").disabled=!edits.size;
  $("undo").disabled=!undo.length;$("redo").disabled=!redo.length;
  paintMap();traceBytes();showMeaning();
}

function draw(){
  const s=selected;
  $("theme").value=skin.name;
  $("role").textContent=s.name+(s.layer?"":" #"+s.id);
  $("paletteName").textContent=skin.name==="SIMPLENIGHT"?"Try Birch Night":"Try Birch Day";
  $("channels").hidden=s.fields.length===1;
  $("channels").replaceChildren(...s.fields.map((f,i)=>{
    const b=button(s.type===2?(i?"Shadow":"Road pen"):s.layer==="streetNames"?["Text","RGB 2","Halo"][i]:"RGB "+(i+1),()=>{commit();channel=i;draw()});
    press(b,i===channel);return b;
  }));
  $("matches").replaceChildren();
  for(const sk of skins){
    if(sk===skin)continue;
    const match=sk.link.get(s.match);
    const b=button("",()=>select(match,channel,sk));
    if(match){
      const v=color(sk,match,channel);
      b.append(chip(v),names[sk.name],el("small",v));
      b.title="Go to the exact key in "+names[sk.name];
    }else{
      b.disabled=true;b.append(names[sk.name],el("small","No match"));
    }
    $("matches").append(b);
  }
  props($("record"),[
    ["Feature / variant",s.feature+" · "+s.variant],["Draw levels",s.low+"–"+s.high],
    ["Style ID",s.id],["Type / row",s.type+" / "+s.index],
    ["Record start",address(s.at)],["RGB field",address(field().pos)],
    ["Key / slot",address(s.key)+" / "+s.slot],["Original",field().before]
  ]);
  const body=skin.data.slice(s.key+2,s.key+30);
  $("fileInfo").replaceChildren(el("div",skin.file),el("b","SHA-256"),el("div",skin.sha256),
    el("b","Key body · 28 bytes"),el("div",[...body].map(hex).join(" ")));
  styleList();refreshPaint();
}
for(const b of $("scope").children)b.onclick=()=>{scope=b.dataset.scope;styleList()};
$("kind").onchange=$("search").oninput=styleList;
$("theme").onchange=e=>{
  const sk=skins.find(v=>v.name===e.target.value),match=sk.link.get(selected.match);
  if(!match)notice("No exact key match. Showing the first road instead.");
  select(match||firstStyle(sk),match?channel:0,sk);
};
$("picker").oninput=e=>change(e.target.value,false);
$("picker").onchange=commit;
$("picker").onblur=commit;
$("hex").onchange=e=>{
  let v=e.target.value.trim();
  if(!v.startsWith("#"))v="#"+v;
  if(/^#[a-f0-9]{6}$/i.test(v))change(v,true);
  else{refreshPaint();notice("Use a six-digit hex colour, e.g. #4596B8.")}
};
$("hex").onkeydown=e=>{
  if(e.key==="Escape")e.target.value=value();
  if(e.key==="Enter"||e.key==="Escape")e.target.blur();
};
$("reset").onclick=()=>applyGroup([[activeKey(),undefined]]);
$("undo").onclick=()=>historyStep(undo,redo,1);
$("redo").onclick=()=>historyStep(redo,undo,2);
$("trace").onclick=()=>{tracing=!tracing;press($("trace"),tracing);paintMap()};
$("compare").onclick=()=>{compare=!compare;press($("compare"),compare);paintMap()};
function applyPalette(skList,which){
  commit();
  applyGroup(skList.flatMap(sk=>sk[which].map(e=>[keyFor(sk,sk.styles[e.id],e.channel),e.after.toUpperCase()])));
  if(!compare)$("compare").click();
}
$("preset").onclick=()=>applyPalette([skin],"example");
$("roadPreset").onclick=()=>applyPalette([skin],"roads");
$("drawLevel").onchange=e=>{
  commit();clearRoad();
  const layer=selected.layer;
  setLevel(+e.target.value);
  if(layer&&!skin.bindings.hasOwnProperty(layer))notice("Class 2 is shown at levels 14–17.");
  const next=layer?(skin.styles[skin.bindings[layer]]||firstStyle(skin)):selected;
  select(next,next.feature===selected.feature?channel:0);
};
document.addEventListener("keydown",e=>{
  if($("studio").hidden||document.querySelector("dialog[open]")||e.target.matches("input,select"))return;
  if((e.ctrlKey||e.metaKey)&&["z","y"].includes(e.key.toLowerCase())){
    e.preventDefault();$(e.shiftKey||e.key.toLowerCase()==="y"?"redo":"undo").click();
  }
});

function recipe(){
  const themes=[];
  for(const sk of skins){
    const changes=[];
    for(const s of sk.styles)s.fields.forEach((f,i)=>{
      const after=edits.get(keyFor(sk,s,i));
      if(after)changes.push({id:s.id,channel:i,before:f.before,after});
    });
    if(changes.length)themes.push({theme:sk.name,sha256:sk.sha256,edits:changes});
  }
  return {format:snap.format,themes};
}
function exportRecipe(){
  commit();
  if(!edits.size)return;
  const a=document.createElement("a");
  a.download="gen4-recipe.json";
  a.href=URL.createObjectURL(new Blob([JSON.stringify(recipe(),null,2)+"\n"],{type:"application/json"}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
  $("changes").close();
  notice("Recipe exported. Source files remain unchanged.");
}
function expect(obj,keys){
  if(!obj||typeof obj!=="object"||Object.keys(obj).sort().join(" ")!==keys)throw Error("Unexpected recipe properties");
}
function loadRecipe(data){
  expect(data,"format themes");
  if(data.format!==snap.format||!Array.isArray(data.themes)||!data.themes.length)throw Error("Invalid recipe");
  const next=new Map(),seen=new Set();
  let focus;
  for(const g of data.themes){
    expect(g,"edits sha256 theme");
    const sk=skins.find(s=>s.name===g.theme);
    if(!sk||sk.sha256!==g.sha256||seen.has(g.theme))throw Error("Repeated theme or source hash mismatch");
    seen.add(g.theme);
    if(!Array.isArray(g.edits)||!g.edits.length)throw Error("Empty theme");
    for(const e of g.edits){
      expect(e,"after before channel id");
      if(!Number.isInteger(e.id)||!Number.isInteger(e.channel))throw Error("Invalid field");
      const s=sk.styles[e.id],f=s?.fields[e.channel];
      if(!f||typeof e.before!=="string"||e.before.toUpperCase()!==f.before||
        typeof e.after!=="string"||!/^#[a-f0-9]{6}$/i.test(e.after)||e.after.toUpperCase()===f.before)
        throw Error("Invalid or stale RGB change");
      const key=keyFor(sk,s,e.channel);
      if(next.has(key))throw Error("Repeated change");
      next.set(key,e.after.toUpperCase());
      if(!focus)focus=[s,e.channel,sk];
    }
  }
  const delta=new Map([...edits.keys()].map(k=>[k,undefined]));
  for(const [k,v] of next)delta.set(k,v);
  applyGroup(delta);select(...focus);
  notice("Loaded "+next.size+" fields. Undo returns to the previous edits.");
}
$("save").onclick=$("export2").onclick=exportRecipe;
$("open").onclick=()=>$("importFile").click();
$("importFile").onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try{
    if(file.size>2000000)throw Error("Recipe exceeds 2 MB");
    loadRecipe(JSON.parse(await file.text()));
  }catch(error){notice("Could not open recipe. "+error.message)}
  e.target.value="";
};
$("close").onclick=()=>$("changes").close();
$("clear").onclick=()=>{
  applyGroup([...edits.keys()].map(k=>[k,undefined]));
  $("changes").close();
};
$("review").onclick=()=>{
  commit();
  let n=0;
  const r=recipe(),list=$("diffList");
  list.replaceChildren();
  for(const g of r.themes){
    const sk=skins.find(s=>s.name===g.theme);
    list.append(el("h3",names[sk.name]));
    for(const e of g.edits){
      const s=sk.styles[e.id],field=s.fields[e.channel];
      n+=toRgb(e.before).filter((v,i)=>v!==toRgb(e.after)[i]).length;
      const row=button("",()=>{$("changes").close();select(s,e.channel,sk)},"diffLine");
      row.append(chip(e.before),e.before,"→",chip(e.after),e.after,el("small",address(field.pos)));
      list.append(row);
    }
  }
  const noun=(count,word)=>count+" "+word+(count===1?"":"s");
  $("summary").textContent=edits.size?[noun(edits.size,"RGB field"),noun(n,"changed byte"),noun(r.themes.length,"theme")].join(" · "):"No pending edits. Choose a colour or try a palette.";
  $("changes").showModal();
};

function report(container,title,intro,stats){
  const bar=el("div",undefined,"stats");
  for(const [label,val] of stats){
    const stat=el("div");stat.append(el("label",label),el("strong",val));bar.append(stat);
  }
  container.replaceChildren(el("h1",title),el("p",intro),bar);
}
function filterBox(parent,placeholder,options){
  const line=el("div",undefined,"head"),input=el("input"),filter=el("select"),total=el("span","","mono");
  input.type="search";input.placeholder=placeholder;input.setAttribute("aria-label",placeholder);
  filter.setAttribute("aria-label","Filter records");
  for(const [value,label] of options)filter.add(new Option(label,value));
  line.append(input,filter,total);parent.append(line);
  return {input,filter,total};
}
function applications(){
  const container=$("apps"),sys=snap.system;
  if(!sys){
    container.append(el("h1","Software inventory"),el("p","To include app manifests, build the snapshot with --system and an extracted E543 system folder."));return;
  }
  const size=a=>a.apk+a.odex;
  const apps=sys.apps.sort((a,b)=>size(b)-size(a));
  const sum=apps.reduce((s,a)=>s+size(a),0);
  report(container,"Software inventory","E543 · "+sys.model+" · Android "+sys.android+
    ". These are static declarations and file sizes from the local system extraction. Startup time, memory use and runtime dependencies are unmeasured.",[
    ["APK files",apps.length],["APK + ODEX",bytes(sum)],["Boot receivers¹",apps.filter(a=>a.boot.length).length],["Persistent apps",apps.filter(a=>a.persistent).length]
  ]);
  const {input,filter,total}=filterBox(container,"Search apps, packages and broadcast actions",[
    ["all","All apps"],["boot","Boot receiver"],["persistent","Persistent"],["shared","Shared user ID"]]);
  const wrap=el("div",undefined,"panes"),list=el("div",undefined,"dataList"),info=el("section",undefined,"appInfo");
  wrap.append(list,info);container.append(wrap,el("p","¹ Apps declaring a receiver for android.intent.action.BOOT_COMPLETED. Persistence is counted separately.","hint"));
  let active=apps.find(a=>a.name==="HKMC_Navi")||apps[0];
  function render(){
    const q=input.value.toLowerCase();
    const filtered=apps.filter(a=>[a.name,a.package,...a.actions].join(" ").toLowerCase().includes(q)&&
      ({all:true,boot:!!a.boot.length,persistent:a.persistent,shared:!!a.uid})[filter.value]);
    total.textContent=filtered.length+" / "+apps.length;
    if(!filtered.includes(active))active=filtered[0];
    list.replaceChildren();info.replaceChildren();
    for(const app of filtered){
      const b=button("",()=>{active=app;render();info.scrollTop=0});
      press(b,app===active);
      const meter=el("span"),line=el("div",undefined,"head");
      line.append(app.name,el("small",bytes(size(app))));
      meter.style.width=Math.max(.5,size(app)/size(apps[0])*100)+"%";
      b.append(line,meter);list.append(b);
    }
    if(!active){list.append(el("p","No matching applications."));return}
    const a=active,dl=el("dl");
    props(dl,[["APK",fmt(a.apk)+" B"],["ODEX",fmt(a.odex)+" B"],["Shared user ID",a.uid||"None declared"],
      ["Persistent",a.persistent?"Yes":"No"],["Boot receiver",a.boot.join(", ")||"None declared"],
      ["Activities / services / receivers",[a.components.activity||0,a.components.service||0,a.components.receiver||0].join(" / ")]]);
    info.append(el("h2",a.name),el("div",a.package,"mono"),dl);
    const peers=apps.map(other=>[other,other.actions.filter(x=>a.actions.includes(x))])
      .filter(([other,shared])=>other!==a&&shared.length).sort((l,r)=>r[1].length-l[1].length);
    info.append(el("h3","Shared receiver actions"),el("p","These apps listen for some of the same broadcasts. Counts show overlapping action names.","hint"));
    const group=el("div");group.style.marginTop="10px";
    for(const [other,shared] of peers){
      const b=button(other.name+" · "+shared.length,()=>{filter.value="all";input.value="";active=other;render();info.scrollTop=0});
      b.title=shared.join("\n");group.append(b);
    }
    if(!peers.length)group.append(el("p","No overlap in this snapshot."));
    info.append(group,el("h3","Declared receiver actions · "+a.actions.length));
    for(const action of a.actions)info.append(el("div",action,"mono"));
  }
  input.oninput=filter.onchange=render;render();
}
function copyPanel(container){
  const panel=el("section",undefined,"copyPanel");
  const input=el("input"),progress=el("progress"),feedback=el("p"),problems=el("div",undefined,"problems");
  input.type="file";input.webkitdirectory=true;input.multiple=true;input.hidden=true;
  input.id="copyFolder";
  const choose=button("Check a copy",()=>input.click(),"solid");
  let controller;
  const stop=button("Cancel",()=>controller?.abort());
  stop.hidden=progress.hidden=true;
  const line=el("div",undefined,"head");
  line.append(el("h3","Read back a copied folder"),choose,stop);
  feedback.textContent="Select the folder containing the .ver file. Files stay on this computer. Only selected files are visible to this check.";
  feedback.setAttribute("role","status");
  panel.append(line,input,feedback,progress,problems);container.append(panel);
  input.onchange=async()=>{
    if(!input.files.length)return;
    controller=new AbortController();
    stop.hidden=progress.hidden=false;choose.hidden=true;
    problems.replaceChildren();progress.value=0;
    feedback.textContent="Comparing the folder with the saved manifest…";
    let last=0;
    try{
      const result=await checkCopy(snap,input.files,controller.signal,(done,total,count,name)=>{
        if(performance.now()-last<120)return;
        last=performance.now();
        progress.max=total;progress.value=done;
        feedback.textContent=bytes(done)+" / "+bytes(total)+" · "+count+" files matched · "+name;
      });
      feedback.textContent=result.count+" / "+result.expected+" files matched including the manifest. "+
        (result.issues.length?result.issues.length+" differences.":"All selected files match the snapshot.");
      for(const [name,reason] of result.issues.slice(0,50))
        problems.append(el("div",reason+" · "+name,"mono"));
      if(result.issues.length>50)problems.append(el("p","Showing the first 50 differences."));
    }catch(error){
      feedback.textContent=error.name==="AbortError"?"Check cancelled. No result recorded.":error.message;
    }finally{
      stop.hidden=progress.hidden=true;choose.hidden=false;
      input.value="";controller=null;
    }
  };
}
function media(){
  const container=$("media"),files=snap.payloads;
  const group=s=>s.includes("/")?s.split("/")[0]:"Root";
  const groups=[...new Set(files.map(f=>group(f[0])))];
  const sum=files.reduce((n,f)=>n+f[1],0)+snap.manifestSize;
  report(container,"Download verification","Source snapshot from "+new Date(snap.checked).toLocaleString()+
    ". Every listed file matched the manifest by size and CRC32 at build time. A card and head unit have not been tested with this package.",[
    ["Matched payloads",files.length+" / "+files.length],["With manifest",bytes(sum)],["16 GB media","Too small"],["32 GB media","Fits by size"]
  ]);
  const details=el("details"),dl=el("dl");
  props(dl,[["Software",snap.version],["Map",snap.map],["Navigation",snap.nav],["Manifest",snap.manifest],
    ["Manifest SHA-256",snap.manifestSha],["Total",fmt(sum)+" B"]]);
  details.append(el("summary","Release details · "+snap.version+" · "+snap.map),dl);
  const tex=snap.resources,reportCard=el("details"),refs=el("dl");
  const totalRefs=Object.values(tex.themes).reduce((n,t)=>n+t.slots,0);
  props(refs,[["Shared archive",tex.file],["RGB / RGBA",tex.rgb+" / "+tex.rgba],
    ...skins.map(sk=>{
      const t=tex.themes[sk.name];
      const shared=sk.roads.filter(edit=>Object.hasOwn(t.roads,edit.id)).length;
      return [names[sk.name],fmt(t.slots)+" references · "+fmt(t.distinct)+" IDs · "+shared+" preset fields with an image ID"];
    })]);
  reportCard.append(el("summary","Skin resources · "+fmt(tex.count)+" textures · "+fmt(totalRefs)+" candidate references in range"),
    refs,el("p","The four skins name the same archive. Each image length matches its dimensions and mip levels. Image IDs are inferred. These file checks cannot establish whether the vehicle accepts edits.","hint"));
  container.append(details,reportCard);copyPanel(container);
  const {input,filter,total}=filterBox(container,"Search filenames or CRC32",[["","All files"],...groups.map(g=>[g,g])]);
  const wrap=el("div",undefined,"ledger"),table=el("table"),head=el("thead"),header=el("tr"),body=el("tbody");
  for(const h of ["Payload path","Bytes","CRC32"])header.append(el("th",h));
  head.append(header);table.append(head,body);wrap.append(table);
  container.append(wrap,el("p","Re-run verify_update.py against another folder with the saved .ver as --reference for a fresh read-back check. This snapshot establishes file consistency only.","hint"));
  function render(){
    const q=input.value.toLowerCase();
    const items=files.filter(([p,n,c])=>(p+" "+c).toLowerCase().includes(q)&&(!filter.value||group(p)===filter.value));
    total.textContent=fmt(items.length)+" files · "+bytes(items.reduce((acc,f)=>acc+f[1],0));
    body.replaceChildren();
    for(const [path,length,crc] of items){
      const row=el("tr");
      row.append(el("td",path),el("td",fmt(length)),el("td",crc.toUpperCase()));body.append(row);
    }
    if(!items.length){const empty=body.insertRow().insertCell();empty.colSpan=3;empty.textContent="No matching files."}
    wrap.scrollTop=0;
  }
  input.oninput=filter.onchange=render;render();
}
function mapModes(){
  const menu=snap.menu,display=menu.display;
  const previews=$("previews"),mode=$("displayMode"),light=$("lightSignal");
  let index=Math.max(0,menu.choices.findIndex(c=>c.theme===skin.name));
  let dim=skin.name===menu.night?2:0,signal=0,target;
  function mark(group,selected){
    [...group.children].forEach((b,i)=>press(b,i===selected));
  }
  function render(){
    mark(previews,index);mark(mode,dim);mark(light,signal);
    const choice=menu.choices[index],resolved=display?display.modes[dim][signal+1]:(dim||signal+1);
    const night=resolved===2;
    target=skins.find(s=>s.name===(night?menu.night:choice.theme));
    $("skinName").textContent=names[target.name];
    $("skinPath").textContent=target.file;
    $("prediction").classList.toggle("night",night);
    $("signalResult").textContent=display?
      ("Active mode · message "+display.message+" / "+resolved+" ("+(night?"night":"day")+")"):"Illustrative mode only";
    $("modeInfo").textContent=!display?"No system extraction in this snapshot. Lighting behavior is illustrative.":
      (dim?"Signal changes update memory without sending a new request. Auto would now select "+
        (signal?"night.":"day."):"Auto follows vehicle illumination. The dashboard dimmer is a separate input. The physical trigger remains unverified.");
    const evidence=$("colourEvidence");
    evidence.replaceChildren(el("div",choice.asset+" · "+choice.atlas+" · 212 × 224","mono"));
    const samples=el("div",undefined,"samples");
    choice.colours.forEach((v,i)=>{
      const sw=el("span");
      sw.append(chip(v),v.toUpperCase());
      sw.title=fmt(choice.counts[i])+" preview pixels";
      samples.append(sw);
    });
    evidence.append(samples,el("p","For this preview alone, "+names[choice.theme]+" scored "+
      choice.error.toFixed(2)+" and "+names[choice.nextTheme]+" came next at "+choice.nextError.toFixed(2)+
      ". Lower RGB error means a closer match.","hint"));
  }
  menu.choices.forEach((row,i)=>{
    const b=button("",()=>{index=i;render()});
    const img=el("img");img.src="data:image/png;base64,"+row.image;
    img.alt="";img.width=212;img.height=224;
    b.append(img,el("strong",row.label),el("small",names[row.theme]));
    previews.append(b);
  });
  [...mode.children].forEach((b,i)=>b.onclick=()=>{dim=i;render()});
  [...light.children].forEach((b,i)=>b.onclick=()=>{signal=i;render()});
  $("editSkin").onclick=()=>{
    const next=target.link.get(selected.match);
    tabs[0].click();
    select(next||firstStyle(target),next?channel:0,target);
    if(!next)notice("No exact key match. Showing the first road instead.");
  };
  $("scoreNote").textContent="Across "+menu.shared+" shared base-map keys and "+menu.trials+
    " assignments, this match had "+menu.error+" levels of RGB error versus "+menu.runnerUp+
    " for the runner-up. Red, green and blue each favor the same mapping.";
  $("nightNote").textContent="Simple Night is darker on "+menu.dimmer+" of "+menu.shared+
    " shared keys. All "+menu.sharedNights+" junction night images match across colors. Junction images and map skins are separate resources.";
  $("startNote").textContent=display?
    "Auto buffers illumination while navigation loads and checks it again during initialization. Verified by tracing "+
    display.cases+" paths through the E543 app callbacks. The native loader was not observed.":
    "Include a matching system directory to trace the app callbacks.";
  render();
}
/*guide.js*/
const tabs=[...document.querySelectorAll("nav button")];
const setup={modes:mapModes,apps:applications,media,art:()=>{$("art").querySelector("iframe").srcdoc=snap.junctions}};
for(const b of tabs)b.onclick=()=>{
  for(const t of tabs){
    $(t.dataset.view).hidden=t!==b;
    press(t,t===b);
  }
  const target=b.dataset.view;
  if(target==="guide")guideList(true);
  if(setup[target]){setup[target]();delete setup[target]}
};
draw();
if(real)applyPalette(skins,"roads");
if(["#modes","#guide"].includes(location.hash))document.querySelector('[data-view="'+location.hash.slice(1)+'"]').click();
