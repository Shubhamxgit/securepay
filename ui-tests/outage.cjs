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
 sql("create function qa_stop() returns trigger language plpgsql as $$ begin raise exception 'QA inbox offline'; end $$; create trigger qa_offline before update on sp_notice for each row execute function qa_stop()");
 try{
 const p=await api('payments',{accountReference:reference,beneficiaryReference:b.reference,amount:30},token);
 assert.equal(p.status,"COMPLETED");
 await new Promise(r=>setTimeout(r,3000));
 assert.equal((await api('accounts',null,token))[0].balance,99970);
 assert.equal((await api("notifications",null,token)).length,0);
 }finally{sql("drop trigger qa_offline on sp_notice; drop function qa_stop()")}
 await new Promise(r=>setTimeout(r,3200));
 assert.equal((await api("notifications",null,token)).length,1);
 console.log("Delivery outage passed");
})()
