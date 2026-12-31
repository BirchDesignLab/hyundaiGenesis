"use strict";
// A calibration scene in local coordinates. Widths, labels and features are
// illustrative. Every named paint is bound to a real RGB field by scene.py.
function town() {
  const paint = k => 'var(--'+k+')';
  function path(k, d, w=0, attr="") {
    return '<path data-layer="'+k+'" d="'+d+'" '+
      (w?'fill="none" stroke="'+paint(k)+'" stroke-width="'+w+'"':'fill="'+paint(k)+'"')+' '+attr+'/>';
  }
  function dot(k,x,y,r) {
    return '<circle data-layer="'+k+'" cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+paint(k)+'"/>';
  }
  function road(k,d,width,shadow=0){
    return (shadow?path(k+"Shadow",d,width+shadow*2):"")+path(k,d,width);
  }
  function text(k,x,y,label,size,angle=0,spacing=0) {
    return '<text data-layer="'+k+'" transform="translate('+x+' '+y+') rotate('+angle+')" text-anchor="middle" font-size="'+size+
      '" letter-spacing="'+spacing+'" font-weight="600" stroke="'+paint("ground")+'" stroke-width="3" stroke-opacity=".76" paint-order="stroke" fill="'+paint(k)+'">'+label+'</text>';
  }
  // Repeatable, individually inset lots instead of a tiled background.
  let seed=51;
  const rand=()=> (seed=seed*16807%2147483647)/2147483647;
  let blocks="", streets="", alleys="";
  for(let x=-170;x<1030;x+=80) {
    streets+="M"+x+" -170v940";
    for(let y=-135;y<760;y+=56) {
      if(x>290 && x<510 && y>=-23 && y<95) continue;
      if((x+170)%160===0 && (y+135)%112===0)alleys+="M"+x+" "+(y+28)+"h80";
      blocks+='<rect data-layer="block" x="'+(x+5)+'" y="'+(y+5)+'" rx="5" width="70" height="46" fill="'+paint('block')+'"/>';
      for(let i=0;i<4;i++) for(let j=0;j<2;j++) {
        if(rand()<.14) continue;
        const w=Math.round(9+rand()*6), h=Math.round(10+rand()*8);
        blocks+='<rect x="'+(x+8+i*17)+'" y="'+(y+8+j*21)+'" width="'+w+'" height="'+h+'" rx="1.5"/>';
      }
    }
  }
  for(let y=-135;y<760;y+=56) streets+='M-170 '+y+'h1200';
  let html=path("ground","M0 0H800V560H0Z")+
    '<g transform="rotate(-18 400 280)"><g data-layer="roof" fill="'+paint("roof")+'">'+blocks+'</g>'+
    road("side",alleys,1.45,.35)+road("street",streets,3.2,.6)+'</g>';
  const park="M321 72L513 10Q524 6 531 19L561 101Q565 112 550 118L363 181Q350 184 346 171L315 87Q312 76 321 72Z";
  html+=path("park",park)+path("park","M0 260L45 244L90 381L0 414ZM545 405L708 351L766 511L562 535Z");
  for(const [x,y,w,h,angle] of [[334,81,186,89,-18],[562,417,145,98,-18],[23,270,42,100,-16]]) {
    let trees='';
    for(let i=0;i<w*.25;i++) trees+=dot("trees",Math.round(rand()*w),Math.round(rand()*h),3+Math.floor(rand()*7));
    html+='<g opacity=".64" transform="translate('+x+' '+y+') rotate('+angle+')">'+trees+'</g>';
  }
  html+=path("ground","M332 115Q422 48 490 81T554 85M389 164L443 99L407 51M563 440L685 400L720 496",2.7,'opacity=".9"');
  html+=path('water','M451 66Q465 46 483 52T509 67Q515 81 495 86T456 89Q443 88 451 66');
  const river='M101 -45C75 55 95 126 162 199S199 309 320 389S511 405 620 481Q699 538 747 611';
  html+=path("park",river,138)+path("trees",river,105,'opacity=".48"')+path('water',river,89);
  html+=path("ground","M199 284q28 34 57 56M236 263l20 26M351 387q46 19 78 17M368 401l36 8M102 89q3 15 13 35",2,'opacity=".31" pointer-events="none"');
  const avenue='M-30 430L176 361Q255 334 311 319L478 266Q538 250 556 207Q580 160 627 146L825 81';
  const diagonal='M243 -26L357 323Q382 393 414 434L511 581';
  const cross='M20 224L254 148M521 592L636 363M638 0L826 532M91 568L335 385L415 361L825 225';
  // A bridge, multi-level roads, rail right-of-way and a cloverleaf.
  html+=road('cross',cross,8,1.2);
  html+=path('sub','M-5 504L188 442Q291 418 440 364L808 244',3,'opacity=".5"')+
    path('ground','M-5 504L188 442Q291 418 440 364L808 244',1.8,'stroke-dasharray="5 4" pointer-events="none"');
  html+=path('ground',diagonal,16)+road('link',diagonal,12)+path('ground',diagonal,1,'opacity=".55" pointer-events="none"');
  const ramps='M399 291Q364 301 376 264C386 230 348 228 346 255L342 294Q338 311 312 319M304 321Q342 308 325 351C315 382 357 388 358 359L364 316Q364 302 402 290';
  html+=road("cross",ramps,6,1.1);
  html+=path('ground','M140 373L310 318',28)+path('ground',avenue,24)+road('main',avenue,17,1.6)+path('ground',avenue,1.3,'opacity=".7" pointer-events="none"');
  const route='M243 496L335 425Q365 402 356 359L342 310Q340 300 355 297L478 258Q534 245 550 204Q575 153 621 139L694 115';
  html+=path('ground',route,10,'opacity=".95"')+path('routeShadow',route,8)+path('route',route,5);
  html+=dot("ground",694,115,13)+dot("route",694,115,9)+dot("ground",694,115,3);
  html+=text("ink",430,109,"CEDAR PARK",13,-18,1.8);
  html+=text("ink",555,295,"BIRCHFIELD",20,0,2.4);
  html+=text("ink",212,90,"WEST END",14,0,2);
  html+=text("sub",411,220,"Union Street",13,-18,.3);
  html+=text("sub",599,375,"Cedar Avenue",13,-18,.3);
  html+=text("sub",441,464,"Alder River",14,10,1.6);
  html+=text("sub",297,194,"Mill Road",12,72,.3);
  html+=text("ink",145,469,"OLD WHARF",15,0,1.6);
  html+=text("sub",626,98,"North Station",13);
  html+='<g transform="translate(215 346)" pointer-events="none"><rect x="-16" y="-12" width="32" height="24" rx="7" fill="#fcfff9" stroke="#44658e" stroke-width="2"/><text fill="#21334e" font-size="15" text-anchor="middle" y="5" font-weight="700">16</text></g>';
  html+='<g transform="translate(438 270) rotate(71)" pointer-events="none"><circle r="26" fill="#156cc1" opacity=".17"/><circle r="17" fill="#1261b1" stroke="#fff" stroke-width="3"/><path d="M0 -11L8 9 0 5 -8 9Z" fill="#fff"/></g>';
  return html;
}

// Compound paths per display class, with shared pens for classes that the
// reference controller combines. North is up. Stroke widths are illustrative.
function roadWorld(data,roadMap,book={}){
  const scene={},labels={},ranks={},strokes=[];
  const scale=400/data.grid, height=800/data.aspect;
  const streets=new Map(),anchors=[],overlays={},areas=[],counts={};
  let skipped=0;
  const project=path=>path.map((n,i)=>Math.round(n*scale*100/(i%2?data.aspect:1))/100);
  function draw(rank,paths){
    const key=roadMap[rank],layer="class"+key;
    (ranks[layer]??=[]).unshift(rank);
    scene[layer]=["2/"+String(key).padStart(4,"0"),0];
    const lines=paths.map((path,i)=>{
      const points=project(path),name=data.names?.[rank][i];
      const d="M"+points.join(" ");
      if(name){
        const id=rank+"/"+name;
        if(!streets.has(id))streets.set(id,{name,rank,layer,paths:[],length:0});
        const street=streets.get(id);
        street.paths.push(d);
        // Use only real segments. Never join roads merely because names match.
        function segment(i,j){
          const x=points[j],y=points[j+1],dx=x-points[i],dy=y-points[i+1];
          const length=Math.hypot(dx,dy);
          if(!length)return;
          const anchor={name,rank,layer,length,x:x-dx/2,y:y-dy/2,angle:Math.atan2(dy,dx)};
          if(length>street.length)Object.assign(street,anchor);
          anchors.push(anchor);
        }
        // Include runs of nearly collinear short segments, common on ramps.
        let start=0,bearing=0;
        for(let j=2;j<points.length;j+=2){
          const angle=Math.atan2(points[j+1]-points[j-1],points[j]-points[j-2]);
          if(j===2)bearing=angle;
          if(Math.cos(angle-bearing)<.985){
            if(j-start>4)segment(start,j-2);
            start=j-2;bearing=angle;
          }
          segment(j-2,j);
        }
        if(points.length-start>4)segment(start,points.length-2);
      }
      return d;
    }).join("");
    const path=name=>'<path data-layer="'+name+'" vector-effect="non-scaling-stroke" stroke="var(--'+name+
      ')" stroke-width="var(--'+name+'Width)" d="'+lines+'"/>';
    strokes.unshift(path(layer+"Shadow")+path(layer));
  }
  for(let i=data.groups.length-1;i>=0;i--)if(data.groups[i].length)draw(i,data.groups[i]);
  for(const [layer,group] of Object.entries(ranks)){
    labels[layer]=(group.length>1?"Classes ":"Class ")+group.join(", ");
  }
  scene.ground=["1/1411",0];labels.ground="Map background";
  if(anchors.length){
    scene.streetNames=["7/2100",0];labels.streetNames="Road names";
    overlays.streetNames="names";
    anchors.sort((a,b)=>b.rank-a.rank||b.length-a.length);
  }
  for(const [category,code,paths] of data.areas||[]){
    // A 2D projection. No substitute paints for missing keys or 3D water.
    const kind=category===0x21?0:1,id=code.toString(16).toUpperCase().padStart(4,"0");
    const feature=kind+"/"+id;
    if(!book[feature]){skipped+=paths.length;continue}
    const overlay=kind===0?"buildings":category===0x22?"water":"land";
    const layer="area"+kind+"_"+id;
    overlays[layer]=overlay;
    counts[overlay]=(counts[overlay]||0)+paths.length;
    scene[layer]=[feature,0];
    labels[layer]=({buildings:"Building",land:"Land",water:"Water"})[overlay]+" · "+id;
    const d=paths.map(p=>"M"+project(p).join(" ")+"Z").join("");
    areas.push('<path data-overlay="'+overlay+'" data-layer="'+layer+'" fill="var(--'+layer+')" d="'+d+'"/>');
  }
  const html='<rect data-layer="ground" width="800" height="'+height+'" fill="var(--ground)"/>'+
    areas.join("")+'<g fill="none" stroke-linecap="round" stroke-linejoin="round">'+strokes.join("")+'</g>'+
    '<g class="streetLabels" data-layer="streetNames" fill="var(--streetNames)" stroke="var(--streetNamesShadow)" stroke-width="3" paint-order="stroke" text-anchor="middle" stroke-linejoin="round" font-weight="600"></g>';
  const views=data.views.map(([name,x,y])=>({name,x:x*scale,y:y*scale/data.aspect}));
  return {scene,labels,html,height,views,counts,skipped,overlays,anchors,
    streets:[...streets.values()].filter(s=>s.length).sort((a,b)=>a.name.localeCompare(b.name,"en")||b.rank-a.rank)};
}

// Layout is in output pixels, independent of the selected palette. Suppress
// duplicate names and reject candidates that touch another label or an edge.
function streetLabels(anchors,box,allow,measure){
  const placed=[],used=new Set();
  for(const a of anchors){
    const {name,rank,layer}=a;
    if(used.has(name)||!allow(layer))continue;
    const x=(a.x-box.left)*box.scale,y=(a.y-box.top)*box.scale;
    if(x<0||y<0||x>box.width||y>box.height)continue;
    const size=rank>=6?14:rank>=4?12:11;
    const width=measure(name,size)+10;
    if(a.length*box.scale<width*.55)continue;
    let angle=a.angle;
    if(angle>Math.PI/2)angle-=Math.PI;
    if(angle<-Math.PI/2)angle+=Math.PI;
    const cos=Math.cos(angle),sin=Math.sin(angle),offset=rank>=6?14:10;
    const cx=x+offset*sin,cy=y-offset*cos;
    const w=(width*cos+(size+8)*Math.abs(sin))/2,h=(width*Math.abs(sin)+(size+8)*cos)/2;
    if(cx-w<6||cy-h<6||cx+w>box.width-6||cy+h>box.height-6)continue;
    if(placed.some(p=>Math.abs(cx-p.x)<w+p.w+18&&Math.abs(cy-p.y)<h+p.h+18))continue;
    placed.push({x:cx,y:cy,w,h,name,size,angle});used.add(name);
    if(placed.length>=60)break;
  }
  return placed;
}

// A separate black/white pass identifies pixels fully covered by a pen.
// Under each sample compare the actual paint against its own road-free map.
function pixelContrast(mask,before,baseBefore,after,baseAfter){
  const linear=Array.from({length:256},(_,i)=>{
    const x=i/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4;
  });
  function light(data,i){
    return .2126*linear[data[i]]+.7152*linear[data[i+1]]+.0722*linear[data[i+2]]+.05;
  }
  function ratio(a,b,i){
    const x=light(a,i),y=light(b,i);
    return Math.max(x,y)/Math.min(x,y);
  }
  const stock=[],edited=[];
  let better=0,worse=0;
  for(let i=0;i<mask.length;i+=4){
    if(mask[i]!==255||baseBefore[i+3]!==255||baseAfter[i+3]!==255)continue;
    const a=ratio(before,baseBefore,i),b=ratio(after,baseAfter,i);
    stock.push(a);edited.push(b);
    if(b>a)better++;else if(b<a)worse++;
  }
  function median(values){
    if(!values.length)return null;
    values.sort((a,b)=>a-b);
    const mid=values.length>>1;
    return values.length%2?values[mid]:(values[mid-1]+values[mid])/2;
  }
  return {count:stock.length,better,worse,stock:median(stock),edited:median(edited)};
}

function installMap(pick) {
  const map=document.getElementById("map"), wipe=document.getElementById("wipe");
  map.innerHTML='<defs><clipPath id="cut"><rect id="crop" height="560"/></clipPath></defs>'+
    '<g id="edited"></g><g id="stock" clip-path="url(#cut)" style="display:none"></g>'+
    '<path id="located" fill="none" stroke="#09b895" vector-effect="non-scaling-stroke" stroke-width="4" stroke-dasharray="5 5" pointer-events="none"/>';
  const edited=document.getElementById("edited"), stock=document.getElementById("stock");
  let x=400,y=280,z=1,drag=null,world=null,view=null,lastTrace="";
  const located=document.getElementById("located"),measure=document.createElement("canvas").getContext("2d");
  const font=size=>'600 '+size+'px "Segoe UI", sans-serif';
  let hidden=new Set(),layoutKey="";
  function textLayout(box){
    if(hidden.has("names"))return [];
    return streetLabels(world.anchors,box,layer=>Number(map.style.getPropertyValue("--"+layer+"Width"))>0,
      (name,size)=>{measure.font=font(size);return measure.measureText(name).width});
  }
  function labelMap(){
    if(!world||!map.clientWidth||!map.clientHeight)return;
    const box=map.viewBox.baseVal,scale=map.clientWidth/box.width;
    const key=[box.x,box.y,box.width,scale,map.clientHeight,hidden.has("names"),map.style.cssText].join();
    if(key===layoutKey)return;
    layoutKey=key;
    const placed=textLayout({left:box.x,top:box.y,scale,width:map.clientWidth,height:map.clientHeight});
    for(const source of [edited,stock]){
      const group=source.querySelector(".streetLabels");
      group.setAttribute("transform","translate("+box.x+" "+box.y+") scale("+1/scale+")");
      group.replaceChildren(...placed.map(({x,y,name,angle,size})=>{
        const text=document.createElementNS(map.namespaceURI,"text");
        text.setAttribute("transform","translate("+x+" "+y+") rotate("+angle*180/Math.PI+")");
        text.setAttribute("dy",".34em");
        text.style.font=font(size);text.textContent=name;
        return text;
      }));
    }
  }
  function point(e) {
    return new DOMPoint(e.clientX,e.clientY).matrixTransform(map.getScreenCTM().inverse());
  }
  function cut(){
    const pct=+wipe.value;
    document.getElementById("split").style.setProperty("--pct",pct+"%");
    const bounds=map.getBoundingClientRect();
    const end=point({clientX:bounds.left+bounds.width*pct/100,clientY:bounds.top}).x;
    document.getElementById("crop").setAttribute("width",Math.max(0,end));
  }
  function move() {
    if(!map.clientWidth||!map.clientHeight||!view)return;
    const ratio=world?map.clientWidth/map.clientHeight:800/560;
    const height=world?.height||560;
    const w=Math.min(800,height*ratio)/(2*z),h=w/ratio;
    x=Math.max(w,Math.min(800-w,x));
    y=Math.max(h,Math.min(height-h,y));
    map.setAttribute("viewBox",[x-w,y-h,w*2,h*2].join(" "));
    document.getElementById("minus").disabled=z===1;
    document.getElementById("plus").disabled=z===limit();
    if(stock.style.display!=="none")cut();
    labelMap();
  }
  function limit(){return world?8:4}
  function zoom(f){z=Math.max(1,Math.min(limit(),z*f)); move()}
  function home(){
    located.removeAttribute("d");
    x=view.x;y=view.y;z=world?3:1;
    move();
  }
  function locate(street){
    if(!street){located.removeAttribute("d");return}
    located.setAttribute("d",street.paths.join(""));
    x=street.x;y=street.y;z=4;move();
  }
  function showOverlays(disabled){
    hidden=disabled;
    for(const path of map.querySelectorAll("[data-overlay]")){
      path.style.display=hidden.has(path.dataset.overlay)?"none":"";
    }
    labelMap();
  }
  function show(next,index){
    if(world!==next||!view){
      world=next;
      edited.innerHTML=stock.innerHTML=world?world.html:town();
      document.getElementById("crop").setAttribute("height",world?.height||560);
      lastTrace=layoutKey="";
      showOverlays(hidden);
    }
    view=world?world.views[index]:{name:"Illustrative town",x:400,y:280};
    map.setAttribute("aria-label",view.name+(world?" · downloaded map, approximate styling":" · synthetic geometry"));
    home();
  }
  map.onpointerdown=e=>{
    if(e.button!==0 || !e.isPrimary)return;
    const layer=e.target.closest("[data-layer]")?.dataset.layer;
    drag={px:e.clientX,py:e.clientY,scale:map.getScreenCTM().a,x,y,layer};
    map.setPointerCapture(e.pointerId);
  };
  map.onpointermove=e=>{
    if(!drag||!e.isPrimary)return;
    const dx=e.clientX-drag.px,dy=e.clientY-drag.py;
    if(Math.abs(dx)+Math.abs(dy)>5)drag.moved=true;
    if(drag.moved){
      map.classList.add("dragging");
      x=drag.x-dx/drag.scale;y=drag.y-dy/drag.scale;move();
    }
  };
  map.onpointerup=e=>{
    if(!e.isPrimary)return;
    if(drag?.layer&&!drag.moved)pick(drag.layer);
    drag=null;map.classList.remove("dragging");
  };
  map.onpointercancel=()=>{drag=null;map.classList.remove("dragging")};
  document.getElementById("plus").onclick=()=>zoom(1.33);
  document.getElementById("minus").onclick=()=>zoom(1/1.33);
  document.getElementById("home").onclick=home;
  wipe.oninput=cut;
  new ResizeObserver(move).observe(map);
  function update(layers,trace,compare) {
    for(const [name,original,value,width] of layers){
      edited.style.setProperty("--"+name,value);
      stock.style.setProperty("--"+name,original);
      if(world&&width!==undefined){
        map.style.setProperty("--"+name+"Width",width);
      }
    }
    if(lastTrace!==trace){
      edited.querySelectorAll(".traced").forEach(el=>el.classList.remove("traced"));
      if(trace)edited.querySelectorAll('[data-layer="'+trace+'"]').forEach(el=>el.classList.add("traced"));
      lastTrace=trace;
    }
    stock.style.display=compare?"":"none";
    document.getElementById("split").hidden=!compare;
    if(compare&&map.clientWidth)cut();
    labelMap();
  }
  function screen(canvas,original,mode="view"){
    // Raster at a fixed pixel count, independent of the browser's pixel ratio.
    const source=original?stock:edited,mask=mode==="mask";
    // Pick the readback-friendly path up front. A backend change during
    // pixel comparisons can otherwise change edge antialiasing mid-test.
    const {width,height}=canvas,ctx=canvas.getContext("2d",{willReadFrequently:true});
    const scale=Math.max(width*z/800,height/world.height);
    const left=Math.min(800-width/scale,Math.max(0,x-width/(2*scale)));
    const top=Math.min(world.height-height/scale,Math.max(0,y-height/(2*scale)));
    ctx.save();
    ctx.clearRect(0,0,width,height);
    ctx.fillStyle=mask?"black":source.style.getPropertyValue("--ground");
    ctx.fillRect(0,0,width,height);
    ctx.scale(scale,scale);ctx.translate(-left,-top);
    ctx.lineJoin=ctx.lineCap="round";
    for(const path of source.querySelectorAll("path")){
      const prop="--"+path.dataset.layer,w=Number(map.style.getPropertyValue(prop+"Width"));
      if(path.dataset.overlay){
        if(mask||hidden.has(path.dataset.overlay))continue;
        ctx.fillStyle=source.style.getPropertyValue(prop);
        ctx.fill(new Path2D(path.getAttribute("d")));
        continue;
      }
      if(!w||mode==="base")continue;
      ctx.lineWidth=w/scale;
      ctx.strokeStyle=mask?(prop.endsWith("Shadow")?"black":"white"):source.style.getPropertyValue(prop);
      ctx.stroke(new Path2D(path.getAttribute("d")));
    }
    ctx.restore();
    if(mode==="base")return;
    ctx.save();
    ctx.textAlign="center";ctx.textBaseline="middle";ctx.lineJoin="round";
    ctx.fillStyle=mask?"black":source.style.getPropertyValue("--streetNames");
    ctx.strokeStyle=mask?"black":source.style.getPropertyValue("--streetNamesShadow");
    ctx.lineWidth=3;
    for(const label of textLayout({width,height,scale,left,top})){
      ctx.save();ctx.translate(label.x,label.y);ctx.rotate(label.angle);
      ctx.font=font(label.size);
      ctx.strokeText(label.name,0,0);ctx.fillText(label.name,0,0);
      ctx.restore();
    }
    ctx.restore();
  }
  function measureRoads(){
    const canvas=document.createElement("canvas");
    canvas.width=800;canvas.height=480;
    const ctx=canvas.getContext("2d",{willReadFrequently:true});
    function pass(original,mode){
      screen(canvas,original,mode);
      return ctx.getImageData(0,0,800,480).data;
    }
    return pixelContrast(pass(true,"mask"),pass(true),pass(true,"base"),pass(false),pass(false,"base"));
  }
  return {show,update,screen,locate,showOverlays,measureRoads};
}

if(typeof module!=="undefined")module.exports={roadWorld,streetLabels,pixelContrast};
