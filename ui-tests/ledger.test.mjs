import test from "node:test";
import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";

const base=process.env.SECUREPAY_TEST_URL;
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base||"") || !process.env.REVIEW_PASSWORD)
  throw Error("Set SECUREPAY_TEST_URL to an isolated loopback demo and supply REVIEW_PASSWORD.");
async function req(path,token,body,status=200,key,method=body?"POST":"GET"){
  const headers={"Content-Type":"application/json"};
  if(token)headers.Authorization="Bearer "+token;
  if(key)headers["Idempotency-Key"]=key;
  const result=await fetch(base+"/api/"+path,{method,headers,body:body?JSON.stringify(body):undefined});
  const json=await result.json().catch(()=>({}));
  assert.equal(result.status,status,path+" "+(json.message||result.status));
  return json;
}
async function register(name){
  const data={email:randomUUID()+"@example.invalid",password:randomUUID(),name,role:"ADMIN"};
  const {reference}=await req("auth/register",null,data,201);
  assert(reference);
  const {token}=await req("auth/login",null,data);
  const profile=await req("users/me",token);
  assert.deepEqual(Object.keys(profile).sort(),["demoInboxUrl","email","name","paymentBands","riskMode","role"]);
  assert.equal(profile.email,data.email);
  assert.equal(profile.name,name);
  assert.equal(profile.riskMode,"SHADOW");
  assert.equal(profile.role,"USER");
  return {token,reference,data};
}
const balance=async token=>(await req("accounts",token))[0].balance;
const add=(from,to)=>req("beneficiaries",from.token,{reference:to.reference,name:"Recipient"});
const send=(a,b,amount,key=randomUUID(),status=200,token=a.token)=>req("payments",token,{
  accountReference:a.reference,beneficiaryReference:b.reference,amount},status,key);

test("Authentication, authorization, retries, decisions, audit and balances",async()=>{
  await req("accounts",null,null,401);
  await req("accounts","bad",null,401);
  await req("auth/register",null,{name:"a",email:"bad",password:"short"},400);
  const a=await register("Alice"),b=await register("Bob"),c=await register("Chris");
  await req("auth/register",null,a.data,409);
  await req("auth/login",null,{...a.data,password:randomUUID()},401);
  await req("admin/fraud-cases",a.token,null,403);
  await req("admin/fraud-cases/unknown",a.token,{action:"APPROVE"},403,null,"PATCH");
  await add(a,b);
  assert.equal((await req("beneficiaries",b.token)).length,0);
  await send(a,b,1,randomUUID(),404,c.token);
  await send(a,c,1,randomUUID(),404);
  await send(a,b,0,randomUUID(),400);
  await send(a,b,"0.001",randomUUID(),400);
  await send(a,b,200000,randomUUID(),409);
  const key=randomUUID();
  const payments=await Promise.all(Array.from({length:6},()=>send(a,b,"150.50",key)));
  assert.equal(new Set(payments.map(p=>p.id)).size,1);
  assert.equal(payments[0].status,"COMPLETED");
  await send(a,b,200,key,409);
  const path="transactions/"+payments[0].id;
  await req(path,c.token,null,404);
  assert.equal((await req(path,b.token)).score,null);
  assert.equal(await balance(a.token),99849.50);
  assert.equal(await balance(b.token),100150.50);
  const confirm=await send(a,b,5000);
  assert.equal(confirm.status,"VERIFY");
  assert.equal(await balance(a.token),99849.50);
  const verify="payments/"+confirm.id+"/verify";
  await req(verify,b.token,{action:"APPROVE"},404);
  await req(verify,a.token,{action:"APPROVE"});
  await req(verify,a.token,{action:"APPROVE"},409);
  const hold=await send(a,b,20000);
  assert.equal(hold.status,"ON_HOLD");
  assert.equal(hold.policy,"rules-v1");
  assert(hold.reasons);
  const reject=await send(a,b,50000);
  assert.equal(reject.status,"REJECTED");
  assert.equal(await balance(a.token),94849.50);
  const admin=(await req("auth/login",null,{email:"reviewer@securepay.invalid",password:process.env.REVIEW_PASSWORD})).token;
  assert((await req("admin/fraud-cases",admin)).some(t=>t.id===hold.id));
  const review=(id,action,status=200)=>req("admin/fraud-cases/"+id,admin,{action,reason:"Test review"},status,null,"PATCH");
  await review(hold.id,"APPROVE");
  await review(hold.id,"APPROVE",409);
  await review(reject.id,"APPROVE",409);
  assert.equal(await balance(a.token),74849.50);
  assert.equal(await balance(b.token),125150.50);
  assert((await req("admin/audit",admin)).some(e=>e.transactionId===hold.id && e.event==="REVIEWED"));
  for(let i=0;i<25 && (await req("notifications",a.token)).length<6;i++)
    await new Promise(resolve=>setTimeout(resolve,200));
  assert((await req("notifications",a.token)).length>=6);
  assert.equal((await req("transactions",c.token)).length,0);
});

test("Concurrent reviews cannot overdraw or double-credit",async()=>{
  const a=await register("Sender"),b=await register("Receiver");
  await add(a,b);
  const admin=(await req("auth/login",null,{email:"reviewer@securepay.invalid",password:process.env.REVIEW_PASSWORD})).token;
  const holds=await Promise.all([1,2,3].map(()=>send(a,b,40000)));
  const resolve=(t,action)=>fetch(base+"/api/admin/fraud-cases/"+t.id,{
    method:"PATCH",headers:{Authorization:"Bearer "+admin,"Content-Type":"application/json"},
    body:JSON.stringify({action,reason:"Concurrency test"})});
  const results=await Promise.all(holds.map(t=>resolve(t,"APPROVE")));
  assert.deepEqual(results.map(r=>r.status).sort(),[200,200,409]);
  const failed=holds[results.findIndex(r=>r.status===409)];
  assert.equal((await req("transactions/"+failed.id,a.token)).status,"ON_HOLD");
  assert.equal((await resolve(failed,"REJECT")).status,200);
  assert.equal(await balance(a.token),20000);
  assert.equal(await balance(b.token),180000);
});

test("Behavior, private assessment, outliers and offline scan",async()=>{
  const a=await register("Profile"), b=await register("Payee");
  await add(a,b);
  await req("behavior",null,null,401);
  await req("scan",null,{text:"https://example.invalid"},401);
  assert.equal((await req("behavior",a.token)).historyCount,0);
  for(const amount of [100,200,300]) {
    const payment=await send(a,b,amount);
    const e=JSON.parse(payment.assessment);
    assert.equal(e.status,"OK");
    assert.equal(e.mode,"SHADOW");
    assert.equal(e.prediction.fraudProbabilityPct,null);
    assert.equal((await req("transactions/"+payment.id,b.token)).assessment,null);
  }
  const f=await req("behavior",a.token);
  assert.equal(f.meanAmount,200);
  assert.equal(f.recent10m,3);
  assert.equal(f.total30d,600);
  assert.equal((await req("behavior",b.token)).historyCount,0);
  const outlier=await send(a,b,1000);
  const e=JSON.parse(outlier.assessment);
  assert.equal(e.features.priorRecipient,3);
  assert.equal(e.prediction.riskIndex,65);
  assert.equal(e.prediction.recommendedAction,"ON_HOLD");
  assert.equal(outlier.status,"VERIFY");
  assert.equal((await req("behavior",a.token)).historyCount,3);
  const url=await req("scan",a.token,{text:"http://192.0.2.1/"});
  assert.equal(url.warnings.length,2);
  await req("scan",a.token,{text:"data:demo"},400);
  const mismatch=await req("scan",a.token,{text:"securepay://pay?to="+b.reference+"&amount=12",expectedRecipient:b.reference,expectedAmount:"14"});
  assert.equal(mismatch.warnings.length,1);
});
