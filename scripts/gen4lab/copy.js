"use strict";
// This reader takes File objects selected by the user. Ignore directory names
// above the manifest and never open unlisted files. Limit reads to 4 MiB.
const crcTable=Uint32Array.from({length:256},(_,value)=>{
  for(let bit=0;bit<8;bit++)value=(value>>>1)^((value&1)?0xedb88320:0);
  return value;
});
async function checkCopy(reference,files,signal,notify=()=>{}) {
  const found=new Map(),issues=[];
  for(const file of files){
    const path=file.webkitRelativePath;
    if(!path||!path.includes("/"))throw Error("Choose one folder containing the update.");
    const name=path.slice(path.indexOf("/")+1);
    if(found.has(name))throw Error("Duplicate file name in the selection.");
    found.set(name,file);
  }
  const total=reference.payloads.reduce((sum,row)=>sum+row[1],0)+reference.manifestSize;
  let count=0,done=0;
  const cancelled=()=>{if(signal.aborted)throw new DOMException("Cancelled","AbortError")};
  const expected=[[reference.manifest,reference.manifestSize,null],...reference.payloads];
  for(const [name,length,crc] of expected){
    cancelled();
    const file=found.get(name);
    found.delete(name);
    if(!file){issues.push([name,"Missing"]);continue}
    if(file.size!==length){issues.push([name,"Size mismatch"]);continue}
    try{
      let match;
      if(crc===null){
        const hash=await crypto.subtle.digest("SHA-256",await file.arrayBuffer());
        const sha=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
        match=sha===reference.manifestSha;
        done+=length;
      }else{
        let state=-1;
        for(let pos=0;pos<length;pos+=4194304){
          cancelled();
          const end=Math.min(pos+4194304,length);
          const block=new Uint8Array(await file.slice(pos,end).arrayBuffer());
          if(block.length!==end-pos)throw Error("Short read");
          for(let i=0;i<block.length;i++)state=(state>>>8)^crcTable[(state^block[i])&255];
          done+=block.length;
          notify(done,total,count,name);
        }
        match=((~state)>>>0).toString(16).padStart(8,"0")===crc;
      }
      if(match)count++;
      else issues.push([name,crc===null?"Manifest differs":"CRC32 mismatch"]);
    }catch(err){
      if(err.name==="AbortError")throw err;
      issues.push([name,"Could not read or verify"]);
    }
  }
  cancelled();
  for(const name of found.keys())issues.push([name,"Unlisted"]);
  return {count,expected:expected.length,done,total,issues};
}

if(typeof module!=="undefined")module.exports={checkCopy};
