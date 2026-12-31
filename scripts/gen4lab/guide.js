"use strict";
// This file shares the editor's in-memory palette. The comparison uses raw
// opaque sRGB before any compositing, texture or display corrections.
function luminance(hexColor){
  const channels=toRgb(hexColor).map(n=>n/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
  return .2126*channels[0]+.7152*channels[1]+.0722*channels[2];
}
function ratio(x,y){
  const a=luminance(x),b=luminance(y);
  return ((Math.max(a,b)+.05)/(Math.min(a,b)+.05)).toFixed(2)+"∶1";
}
function roadTones(sk,s,n=level){
  const ground=sk.styles[resolveLevel(sk.families[snap.scene.ground[0]],n)[3][0]];
  const body=sk.roads.find(e=>e.id===s.id&&e.channel===0);
  return [
    ["Stock",s.fields[0].before,ground.fields[0].before],
    ["Edited",color(sk,s,0),color(sk,ground,0)],
    ...(body?[["Road preset",body.after,ground.fields[0].before]]:[])
  ];
}
function showMeaning(){
  const s=selected,[label,basis]=snap.book[s.feature];
  const header=el("div",undefined,"head");
  header.append(el("span",s.feature+" · "+basis,"mono"),button("Inspect →",()=>{
    guideKey=s.feature;guideLevel=Math.max(s.low,Math.min(s.high,level));
    $("guideTheme").value=skin.name;
    $("familyType").value=s.type;$("familySearch").value=$("grade").value="";
    document.querySelector('[data-view="guide"]').click();
  },"text"));
  const card=$("meaning");
  const title=real&&s.layer&&s.type===2?s.name+" → key "+s.feature.slice(2):label;
  card.replaceChildren(header,el("strong",title+" · #"+s.id));
  if(s.type===2){
    const [old,current]=roadTones(skin,s);
    const note=channel?(field().alpha?"Shadow pass · RGB +16":"Transparent shadow · alpha stays zero"):
      "Pen vs. base · "+ratio(old[1],old[2])+" → "+ratio(current[1],current[2]);
    card.append(el("div",note,"mono"));
  }else{
    card.append(el("div","Variant "+s.variant+" · levels "+s.low+"–"+s.high,"mono"));
  }
}

let guideKey="2/0008",guideLevel=14;
const entries=Object.entries(snap.book);
const guideSkin=()=>skins.find(s=>s.name===$("guideTheme").value);
$("familyType").add(new Option("All types",""));
for(const [tag,name] of Object.entries(types))$("familyType").add(new Option(name,tag));
$("familyType").value="2";
$("guideSummary").textContent=["E543 lookup","Palette","Type only"].map(kind=>{
  const n=entries.filter(([,v])=>v[1]===kind).length;
  return fmt(n)+" "+({"E543 lookup":"families tied to E543 logic",Palette:"color candidates","Type only":"with only a type identified"})[kind];
}).join("   ·   ")+".  The vehicle’s own E483 renderer remains unverified.";

function guideList(scroll=false){
  const sk=guideSkin(),q=$("familySearch").value.trim().toLowerCase(),type=$("familyType").value;
  const grade=$("grade").value;
  const filtered=entries.filter(([key,[name,basis,source]])=>{
    const kind=key.split("/")[0];
    if(type&&kind!==type||grade&&basis!==grade)return false;
    if(/^#\d+$/.test(q))return sk.families[key].some(v=>v[3].includes(+q.slice(1)));
    return !q||[key,name,source,types[kind]].some(x=>x.toLowerCase().includes(q));
  });
  $("familyCount").textContent=fmt(filtered.length)+" of "+fmt(entries.length);
  const list=$("familyList"),frag=document.createDocumentFragment();
  $("keyDetail").hidden=!filtered.length;
  if(!filtered.length){
    list.replaceChildren(el("p","No matches. Clear the filters or try a style ID such as #721.","empty"));
    return;
  }
  if(!filtered.some(([key])=>key===guideKey))guideKey=filtered[0][0];
  for(const [key,[name,basis]] of filtered){
    const variants=sk.families[key],s=sk.styles[resolveLevel(variants,guideLevel)[3][0]];
    const row=button("",()=>{
      guideKey=key;
      for(const old of list.querySelectorAll('[aria-pressed="true"]'))press(old,false);
      press(row,true);guideDetail();
    });
    const text=el("span");
    text.append(el("b",name),el("small",key+" · "+basis,"mono"));
    row.append(chip(color(sk,s,0)),text,el("small",variants.length>1?"×"+variants.length:"","mono"));
    press(row,key===guideKey);
    frag.append(row);
  }
  list.replaceChildren(frag);
  if(scroll){
    const active=list.querySelector('[aria-pressed="true"]');
    list.scrollTop+=active.getBoundingClientRect().top-list.getBoundingClientRect().top-84;
  }
  guideDetail();
}
function guideDetail(){
  const sk=guideSkin(),variants=sk.families[guideKey];
  const [label,basis,source,note]=snap.book[guideKey];
  const [num,low,high,ids]=resolveLevel(variants,guideLevel);
  const sample=sk.styles[ids[0]],fallback=guideLevel<low||guideLevel>high;
  const info=$("familyInfo");
  info.replaceChildren(el("div",types[sample.type]+"   /   "+guideKey+"   ·   "+basis,"eyebrow"),
    el("h2",label),el("p",note));
  if(source)info.append(el("div",source,"mono"));
  const track=el("div",undefined,"levelTrack");
  for(let n=0;n<=21;n++){
    const v=variants.find(([,lo,hi])=>lo<=n&&n<=hi);
    const b=button(n,()=>{
      guideLevel=n;guideList();
      $("levelGrid").querySelector('[aria-pressed="true"]').focus({preventScroll:true});
    });
    press(b,n===guideLevel);
    if(v){
      b.style.setProperty("--keyColor",color(sk,sk.styles[v[3][0]],0));
      b.classList.add("inRange");
    }
    b.title=v?"Level "+n+" · variant "+v[0]+" · #"+v[3][0]:"Level "+n+" · outside declared ranges";
    track.append(b);
  }
  $("levelGrid").replaceChildren(el("h3","Draw level "+guideLevel),track,el("p",
    (fallback?"Outside the declared ranges. The reference lookup falls back to variant 1. Visibility is unknown.":
    "Variant "+num+" of "+variants.length+" · levels "+low+"–"+high+" · "+ids.length+(ids.length===1?" style":" styles")),"hint"));
  const slots=$("familySlots");slots.replaceChildren();
  for(const id of ids){
    const s=sk.styles[id],row=el("div",undefined,"slot");
    row.append(el("strong","#"+id),el("span","Slot "+s.slot,"mono"));
    s.fields.forEach((f,c)=>{
      const v=color(sk,s,c);
      const b=button("",()=>{
        commit();
        setLevel(Math.min(17,Math.max(1,guideLevel)));
        scope="all";$("search").value=$("kind").value="";
        tabs[0].click();select(s,c,sk);
      });
      b.append(chip(v),s.type===2?(c?"Shadow":"Pen"):"+"+(f.pos-s.at),el("span",v,"mono"));
      b.title="Open "+address(f.pos)+" in the editor · alpha "+f.alpha+"/255";
      if(!f.alpha)b.classList.add("zero");
      row.append(b);
    });
    slots.append(row);
  }
  slots.append(el("p","Select a swatch to edit the field. A diagonal line marks zero alpha. Levels describe file ranges. The test map covers levels 1–17.","hint"));
  const panel=$("roadReadout");panel.replaceChildren();
  if(sample.type!==2)return;
  const code=parseInt(guideKey.split("/")[1],16);
  const diagram=el("div",undefined,"roadDiagram");
  const active=variants.map(v=>v[3][0]);
  const edited=sk.roads.some(e=>active.includes(e.id));
  const shadow=sample.fields[1].alpha;
  for(const [name,fg,bg] of roadTones(sk,sample,guideLevel)){
    const card=el("div");
    const strip=el("div",undefined,"roadStrip");
    strip.style.background=bg;
    const pen=el("i");
    pen.style.background=fg;
    if(shadow)pen.style.borderColor=name==="Edited"?color(sk,sample,1):name==="Stock"?sample.fields[1].before:
      sk.roads.find(e=>e.id===sample.id&&e.channel===1)?.after||sample.fields[1].before;
    strip.append(pen);
    card.append(strip,el("small",name),el("b",ratio(fg,bg)));
    diagram.append(card);
  }
  const title=el("div",undefined,"head");
  title.append(el("h3","Pen contrast against the map background"));
  if(edited)title.append(button("Boost roads →",()=>{
    setLevel(Math.min(17,Math.max(1,guideLevel)));
    scope="layers";tabs[0].click();
    select(sample,0,sk);applyPalette([sk],"roads");
  },"text"));
  panel.append(title,diagram,el("p","Ratios use stored RGB values against 1/1411. Road widths, shadows and screen brightness affect the visible result.","hint"));
  if(code<=8){
    const path=el("div",undefined,"incoming");
    path.append(el("small","Incoming class → key","mono"));
    snap.roadMap.forEach((k,i)=>{
      const b=button(i+" → "+k,()=>{
        guideKey="2/"+hex(k).padStart(4,"0");
        $("familyType").value="2";$("familySearch").value=$("grade").value="";
        guideList(true);
      });
      press(b,k===code);path.append(b);
    });
    panel.append(path);
  }
}
for(const id of ["familyType","familySearch","grade","guideTheme"])$(id).oninput=()=>{
  const q=$("familySearch").value.trim();
  if(/^#\d+$/.test(q)){
    const s=guideSkin().styles[+q.slice(1)];
    if(s){
      if(id==="familySearch")$("familyType").value=$("grade").value="";
      guideKey=s.feature;guideLevel=Math.max(s.low,Math.min(s.high,guideLevel));
    }
  }
  guideList(true);
};
$("clearFamily").onclick=()=>{
  $("familyType").value=$("familySearch").value=$("grade").value="";guideList(true);
};
