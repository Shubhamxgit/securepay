const {execFileSync}=require("child_process"),assert=require("assert").strict;
const sql=s=>execFileSync("docker",["exec","securepay-qa-db-1","psql","-U","securepay","-v","ON_ERROR_STOP=1","-c",s]);
async function api(path,data,token){
 const r=await fetch("http://127.0.0.1:18083/api/"+path,{method:data?"POST":"GET",headers:{"Content-Type":"application/json",Authorization:token?"Bearer "+token:"","Idempotency-Key":crypto.randomUUID()},body:data?JSON.stringify(data):undefined});
 assert(r.ok,path+" "+r.status);return r.json();
}
(async()=>{
 const a={email:crypto.randomUUID()+"@example.invalid",password:crypto.randomUUID(),name:"Outage test"};
 const {reference}=await api('auth/register',a);
 const b=await api('auth/register',{...a,email:crypto.randomUUID()+"@example.invalid"});
 const {token}=await api('auth/login',a);
 await api('beneficiaries',{name:'Receiver',reference:b.reference},token);
 const payload={accountReference:reference,beneficiaryReference:b.reference,amount:30};
 const risk="securepay-qa-risk-1";
 execFileSync("docker",["pause",risk]);
 try{
   const p=await api("payments",payload,token);
   assert.equal(p.status,"ON_HOLD");
   const e=JSON.parse(p.assessment);
   assert.equal(e.mode,"REQUIRED");
   assert.equal(e.status,"UNAVAILABLE");
   assert.equal((await api("accounts",null,token))[0].balance,100000);
   console.log("Required timeout held without debit",e.latencyMs);
 }finally{execFileSync("docker",["unpause",risk])}
 const next=await api("payments",payload,token);
 assert.equal(next.status,"COMPLETED");
 assert.equal((await api("accounts",null,token))[0].balance,99970);
 console.log("Scoring recovered");
})()
