"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
const {crc32}=require("node:zlib");
const {checkCopy}=require("../scripts/gen4lab/copy.js");

function file(path,bytes){
  const blob=new Blob([bytes]);
  blob.webkitRelativePath="another name/"+path;
  return blob;
}
const reference={
  manifest:"model.ver",manifestSize:3,manifestSha:createHash("sha256").update("abc").digest("hex"),
  payloads:[["data/file",9,"cbf43926"],["empty",0,"00000000"]]
};
const complete=[file("model.ver","abc"),file("data/file","123456789"),file("empty","")];
const signal=()=>new AbortController().signal;

test("complete renamed folder including zero-length payload",async()=>{
  const result=await checkCopy(reference,complete,signal());
  assert.deepEqual(result,{count:3,expected:3,done:12,total:12,issues:[]});
});

test("same-size corruption, manifest change, missing and unlisted files",async()=>{
  const extra=file("spare","no");
  extra.slice=()=>assert.fail("This file must never be read");
  const result=await checkCopy(reference,[file("model.ver","xyz"),file("data/file","123456780"),extra],signal());
  assert.deepEqual(result.issues,[["model.ver","Manifest differs"],["data/file","CRC32 mismatch"],
    ["empty","Missing"],["spare","Unlisted"]]);
});

test("short files, unreadable files and duplicate entries",async()=>{
  const broken=file("data/file","123456789");
  broken.slice=()=>{throw Error("removed")};
  const result=await checkCopy(reference,[complete[0],broken,file("empty","x")],signal());
  assert.deepEqual(result.issues,[["data/file","Could not read or verify"],["empty","Size mismatch"]]);
  await assert.rejects(checkCopy(reference,[...complete,complete[1]],signal()),/Duplicate/);
});

test("bounded reads match an independent CRC and cancellation stops between blocks",async()=>{
  const bytes=new Uint8Array(4194339).fill(37);
  const ref={...reference,payloads:[["big",bytes.length,crc32(bytes).toString(16).padStart(8,"0")]]};
  const files=[complete[0],file("big",bytes)],events=[];
  const result=await checkCopy(ref,files,signal(),n=>events.push(n));
  assert.equal(result.count,2);
  assert.deepEqual(events,[4194307,bytes.length+3]);
  const ctrl=new AbortController();
  await assert.rejects(checkCopy(ref,files,ctrl.signal,()=>ctrl.abort()),{name:"AbortError"});
});
