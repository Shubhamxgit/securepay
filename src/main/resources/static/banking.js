import {money} from "./wallet.mjs";
const $=s=>document.querySelector(s);
const main=$("#main"), dialog=$("#receipt");
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date=s=>new Date(s).toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"});
let token=sessionStorage.getItem("jwt"), user, accounts=[], contacts=[], rows=[], version=0, timer;
const admin=()=>user?.role==="ADMIN";
const title=(h,sub)=>`<h1>${esc(h)}</h1><p class="sub">${esc(sub)}</p>`;
const button=(text)=>`<button class="primary">${text}</button>`;
const nameInput=`<label>Name<input name="name" required maxlength="80"></label>`;
const empty=text=>`<p class="empty">${text}</p>`;
function notify(text){
  $("#toast").textContent=text;
  clearTimeout(timer);timer=setTimeout(()=>$("#toast").textContent="",5000);
}
function logout(){
  token=user=null;sessionStorage.removeItem("jwt");dialog.close();location.hash="login";render();
}
$("#logout").onclick=logout;
async function api(path,body,method=body?"POST":"GET",key){
  const headers={"Content-Type":"application/json"};
  if(token) headers.Authorization="Bearer "+token;
  if(key) headers["Idempotency-Key"]=key;
  const response=await fetch("/api/"+path,{headers,method,body:JSON.stringify(body)});
  const result=await response.json().catch(()=>({}));
  if(!response.ok){
    if(response.status===401 && token) logout();
    const error=Error(result.message || (response.status===401?"Sign in again.":"Request could not be completed."));
    error.status=response.status;
    throw error;
  }
  return result;
}
function bind(id,handler){
  const form=$(id);
  form.onsubmit=async e=>{
    e.preventDefault();
    if(form.classList.contains("busy"))return;
    const data=Object.fromEntries(new FormData(form));
    form.classList.add("busy");
    form.querySelectorAll("button").forEach(b=>b.disabled=true);
    try{await handler(data,e.submitter?.value)}
    catch(error){
      const message=error.status?error.message:"Connection interrupted. Check history before retrying.";
      if(dialog.open) $("#issue").textContent=message;else notify(message);
    }finally{
      form.classList.remove("busy");
      form.querySelectorAll("button").forEach(b=>b.disabled=false);
    }
  };
}
function auth(register){
  main.innerHTML=`<div class="welcome"><section class="balance card">
  <div class="eyebrow">SecurePay / Simulated wallet</div><h1>See why a payment<br>needs a second look.</h1>
  <p>Send fictional funds, inspect the rules behind each decision and follow a transfer through review.</p>
  <div class="paths">Approve · Confirm · Hold · Reject</div></section>
  <section class="card"><h2>${register?"Open a demo wallet":"Sign in"}</h2>
  <p class="muted">Use a unique demo password. For Gmail delivery, register with an email address you can access.</p>
  <form id="auth">${register?nameInput:""}
  <label>Email<input name="email" type="email" required autocomplete="username" maxlength="254" ${register?'placeholder="your-name@example.test"':""}></label>
  <label>Password<input type="password" name="password" required minlength="10" maxlength="72" autocomplete="${register?"new-password":"current-password"}" placeholder="At least 10 characters"></label>
  ${button(register?"Create wallet":"Sign in")}</form>
  <p><a href="${register?"#login":"#register"}">${register?"Back to sign in":"Create a demo wallet"}</a></p></section></div>`;
  bind("#auth",async data=>{
    if(register)await api("auth/register",data);
    token=(await api("auth/login",data)).token;
    sessionStorage.setItem("jwt",token);
    location.hash="dashboard";
  });
}
const incoming=t=>accounts.some(a=>a.reference===t.beneficiaryReference);
const other=t=>incoming(t)?t.accountReference:t.beneficiaryReference;
const recipient=t=>contacts.find(c=>c.reference===other(t))?.name || other(t);
const state=t=>`<span class="pill ${t.status}">${t.status.replaceAll("_"," ")}</span>`;
function table(items){
  if(!items.length)return empty(admin()?"No payments awaiting review.":"No matching payments yet.");
  return `<div class="tablewrap"><table><thead><tr><th>Date</th><th>Counterparty</th><th>Decision</th><th class="money">Amount</th><th>Record</th></tr></thead><tbody>
  ${items.map(t=>`<tr><td>${date(t.createdAt)}</td><td>${esc(recipient(t))}</td><td>${state(t)}</td>
  <td class="money">${incoming(t)?"+ ":""}${money(t.amount)}</td>
  <td><button class="secondary" data-id="${t.id}">${admin()?"Review":t.status==="VERIFY"?"Confirm":"Details"}</button></td></tr>`).join("")}</tbody></table></div>`;
}
function evidence(t){
  if(!t.assessment || incoming(t))return "";
  const e=JSON.parse(t.assessment), p=e.prediction, f=e.features;
  const status={UNAVAILABLE:"Scoring unavailable",STALE:"History changed before settlement",INVALID:"Invalid scoring response",DISABLED:"Rules only"};
  return `<section class="explain"><div class="eyebrow">${esc(e.mode)} · ${e.latencyMs} ms</div>
    ${p?`<h3>${p.fraudProbabilityPct!=null?"Estimated fraud probability · "+esc(p.fraudProbabilityPct)+"%":"Risk index · "+esc(p.riskIndex)+" / 100"}</h3>
    <meter aria-label="Risk score" min="0" max="100" value="${p.fraudProbabilityPct??p.riskIndex}"></meter>
    <small>${p.fraudProbabilityPct!=null?"Calibrated on synthetic benchmark data.":"Index on a 100-point scale."} ${esc(p.modelVersion)}</small>
    <ul>${p.reasons.map(r=>`<li>${esc(r)}</li>`).join("")}</ul>
    ${p.observations?.length?`<small>History observations</small><ul>${p.observations.map(r=>`<li>${esc(r)}</li>`).join("")}</ul>`:""}
    <p>Model recommendation · ${esc(p.recommendedAction)}</p>`:`<p>${esc(status[e.status]||"No assessment")}</p>`}
    <small>At scoring time · ${f.historyCount} prior payments · ${f.priorRecipient} to this recipient${f.historyCount?" · Average "+money(f.meanAmount):""}</small>
    <p>${e.mode==="SHADOW"?"Only Java rules determined this decision.":e.mode==="REQUIRED"?"Uncertain assessments require review.":"Java rules only."}</p></section>`;
}
function insights(f){
  const outgoing=rows.filter(t=>!incoming(t));
  const cards=[["Completed",f.historyCount],["Average amount",f.historyCount?money(f.meanAmount):"—"],["Recipients paid",f.distinctRecipients],["Last 10 minutes",f.recent10m]];
  main.innerHTML=title("Payment insights","Your completed outgoing payments across all accounts. Refresh this tab to update.")+
    `<div class="stats">${cards.map(([label,value])=>`<div class="card"><div class="label">${label}</div><div class="stat">${value}</div></div>`).join("")}</div>
    <div class="grid"><section class="card"><h2>Decision history</h2>
    <p class="muted">Open a record to compare the Java decision with its assessment.</p>
    ${table(outgoing.slice(0,10))}</section><aside><section class="card"><h2>Spending windows</h2>
    ${[["24 hours","24h"],["7 days","7d"],["30 days","30d"]].map(([label,k])=>`<div class="item"><h3>${label} · ${money(f["total"+k])}</h3>
    <meter aria-label="${label} share of monthly spending" min="0" max="${f.total30d||1}" value="${f["total"+k]}"></meter>${f["count"+k]} payments</div>`).join("")}
    <p>${f.gapSeconds===null?"No settled history yet.":"Last payment "+Math.floor(f.gapSeconds/60)+" minutes ago."}</p></section>
    <section class="card"><h2>Latest assessment</h2>${outgoing.length?evidence(outgoing[0])||"No assessment recorded.":"Make a simulated payment to see its signals."}</section></aside></div>`;
}
function scanner(){
  $("#main").insertAdjacentHTML("beforeend",`<section class="card"><h2>Check a QR code or URL</h2>
    <p class="muted">Use a fictional link or one PNG/JPEG up to 1 MB. We check the text locally without visiting links. This optional check never initiates a payment.</p>
    <form id="check"><label>URL or SecurePay request<input name="text" maxlength="2048" placeholder="https://example.invalid"></label>
    <label>Or upload a QR image<input id="qr" type="file" accept="image/png,image/jpeg"></label>
    ${button("Check input")}</form><div id="finding" role="status"></div></section>`);
  let revision=0;
  const clear=()=>{revision++;$("#finding").textContent=""};
  $("#check").oninput=clear;
  if($("#payment"))$("#payment").oninput=clear;
  bind("#check",async d=>{
    clear();
    const rev=revision, output=$("#finding"), file=$("#qr").files[0];
    if(Boolean(file)===Boolean(d.text.trim())){output.textContent="Choose one image or one URL.";return}
    if(file && file.size>1048576){output.textContent="Choose an image up to 1 MB.";return}
    const payment=$("#payment")?new FormData($("#payment")):new FormData();
    const data={expectedRecipient:payment.get("beneficiaryReference"),expectedAmount:payment.get("amount")};
    if(file){
      data.image=await new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve(reader.result.split(",")[1]);
        reader.onerror=reject;
        reader.readAsDataURL(file);
      });
    }else data.text=d.text.trim();
    const result=await api("scan",data);
    if(rev!==revision)return;
    output.innerHTML=`<h3>${esc(result.kind)} · ${esc(result.subject)}</h3>
    <p>${result.warnings.map(esc).join(" ")||"No configured warning triggered. This does not verify safety."}</p>
    ${result.phishingAssessment?`<p>URL model · ${result.phishingAssessment.flagged?"Flagged":"Below threshold"}
      · score ${esc(result.phishingAssessment.modelScore)} <small>Uncalibrated benchmark score</small></p>`:""}`;
  });
}
function details(t){
  const decision=admin() || t.status==="VERIFY";
  const needsOtp=!admin() && t.status==="VERIFY" && t.decision==="OTP";
  const warning=t.decision==="WARN";
  const band=["WARN","OTP","REJECT","APPROVE"].includes(t.decision) && t.status!=="COMPLETED" && !(t.status==="REJECTED" && t.decision!=="REJECT");
  $("dialog div").innerHTML=`<h2>${admin()?"Review held payment":"Payment details"}</h2>${state(t)}
    <div class="amount">${money(t.amount)}</div>
    <div class="note">${incoming(t)?"Incoming transfer":t.policy==="demo-history"?esc(t.reasons):band?({WARN:"Warning · Check the recipient and amount before continuing.",OTP:"Email verification required. No funds have moved.",REJECT:"Payment blocked by the payment policy. No funds moved.",APPROVE:"Payment approved."}[t.decision]):`<p>${esc(t.reasons)}</p>Initial decision · ${esc(t.decision.replaceAll("_"," "))}`}
    ${t.policy==="model-context-v2"?`<p>${esc(t.reasons)}</p>`:""}</div>
    ${evidence(t)}<dl><dt>From</dt><dd>${esc(t.accountReference)}</dd><dt>To</dt><dd>${esc(t.beneficiaryReference)}</dd>
    <dt>Time</dt><dd>${date(t.createdAt)}</dd><dt>Transaction ID</dt><dd>${t.id}</dd></dl>
    ${needsOtp?`<p>Enter the six-digit code for ${esc(user.email)}.</p>
    <form id="otp-form"><label>Email code<input name="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code" required></label>
    <button class="primary">Verify and pay</button></form><button id="resend-otp" class="secondary">Send another code</button>`:
    decision?`<form id="decision">${admin()?'<label>Review reason<input required name="reason" maxlength="80"></label>':warning?'<p>Only continue if you recognize this payment.</p>':'<p>Simulated verification. Confirm only if you intended this transfer.</p>'}
    <button class="primary" value="APPROVE">${admin()?"Approve":"Confirm payment"}</button>
    <button class="secondary" value="REJECT">Reject</button></form>`:""}<p role="alert" id="issue"></p>`;
  dialog.showModal();
  if(needsOtp){
    bind("#otp-form",async data=>{
      await api("payments/"+t.id+"/otp/verify",data);
      dialog.close();notify("Email verified. Payment completed.");await render();
    });
    $("#resend-otp").onclick=async()=>{
      try{await api("payments/"+t.id+"/otp",{});notify("Code sent.");}
      catch(e){$("#issue").textContent=e.message;}
    };
    if(t.emailStatus==="RETRY_AVAILABLE")$("#issue").textContent="A code was recently requested. Check your inbox or request another after 60 seconds.";
    if(t.emailStatus==="DELIVERY_FAILED")$("#issue").textContent="Email delivery failed. Check the mail configuration and request another code.";
  }
  if(decision && !needsOtp)bind("#decision",async(data,action)=>{
    const result=await api(admin()?"admin/fraud-cases/"+t.id:"payments/"+t.id+"/verify",{...data,action},admin()?"PATCH":"POST");
    dialog.close();notify("Payment "+result.status.toLowerCase());await render();
  });
}
main.onclick=async e=>{
  const id=e.target.closest("[data-id]")?.dataset.id;
  if(!id)return;
  try{details(admin()?rows.find(t=>t.id===id):await api("transactions/"+id))}catch(error){notify(error.message)}
};
function dashboard(){
  const total=accounts.reduce((sum,a)=>sum+Math.round(a.balance*100),0)/100;
  main.innerHTML=title("Welcome, "+user.name,"Your wallet at a glance.")+`<div class="grid"><section>
    <div class="card balance"><div class="label">Total balance · ${accounts.length} account${accounts.length===1?"":"s"}</div><div class="amount">${money(total)}</div>
    <small>${rows.filter(t=>["ON_HOLD","VERIFY"].includes(t.status)).length} pending decisions · No funds reserved</small>
    <a class="send" href="#pay">Make a payment ↗</a></div>
    <div class="card"><h2>Recent activity</h2>${table(rows.slice(0,5))}<p><a href="#history">All transactions →</a></p></div></section>
    <aside><div class="card"><h2>My accounts</h2>${list(accounts,true)}</div><div class="card"><h2>Recipients</h2>${list(contacts,false)}<p><a href="#beneficiaries">Manage recipients →</a></p></div></aside></div>`;
}
function list(items,account){
  return items.map(a=>`<div class="item"><h3>${esc(a.name)} ${a.active?"":"· Inactive"}</h3><span class="muted">${esc(a.reference)}</span>
  ${account?`<div class="money">${money(a.balance)}</div>`:""}${a.active?`<a href="#pay?${account?"from":"to"}=${a.reference}">Pay ${account?"from here":"recipient"} →</a>`:""}</div>`).join("") || empty("No recipients saved.");
}
function manage(isAccount){
  main.innerHTML=title(isAccount?"Accounts":"Beneficiaries",isAccount?"Share a simulated reference with another demo user to receive funds.":"Use a different SecurePay user's simulated account reference.")+`<div class="grid"><section class="card">${list(isAccount?accounts:contacts,isAccount)}</section>
  <section class="card"><h2>${isAccount?"New account · ₹0.00":"Add recipient"}</h2><form id="entry">${nameInput}
  ${isAccount?"":'<label>Account reference<input name="reference" pattern="[Ss][Pp][A-Fa-f0-9]{16}" required maxlength="18" placeholder="SP + 16 characters"></label>'}
  ${button(isAccount?"Create account":"Add recipient")}</form></section></div>`;
  bind("#entry",async d=>{
    await api(isAccount?"accounts":"beneficiaries",{...d,reference:d.reference?.toUpperCase()});
    notify("Saved.");await render();
  });
}
function reviewerManagement(items){
  main.innerHTML=title("Reviewers","Reviewers can approve or reject held payments and manage reviewer accounts.")+
    `<div class="grid"><section class="card"><h2>Reviewer accounts</h2>
    ${items.map(r=>`<div class="item"><h3>${esc(r.name)}</h3><span class="muted">${esc(r.email)}</span></div>`).join("")||empty("No reviewers found.")}</section>
    <section class="card"><h2>Add reviewer</h2><form id="reviewer-entry">${nameInput}
    <label>Email<input name="email" type="email" required maxlength="254" autocomplete="off"></label>
    <label>Reviewer password<input name="password" type="password" required minlength="12" maxlength="72" autocomplete="new-password"></label>
    <p class="muted">Use a unique password of at least 12 characters. Share it securely with the reviewer.</p>
    ${button("Create reviewer")}</form></section></div>`;
  bind("#reviewer-entry",async data=>{
    await api("admin/reviewers",data);
    notify("Reviewer created.");await render();
  });
}
function payment(){
  const params=new URLSearchParams(location.hash.split("?")[1]);
  function options(items,key){
    return items.filter(a=>a.active).map(a=>`<option value="${a.reference}" ${params.get(key)===a.reference?"selected":""}>${esc(a.name)} · ${a.reference} ${key==="from"?money(a.balance):""}</option>`).join("");
  }
  main.innerHTML=title("Make a payment","Only completed payments change balances.")+`<div class="grid"><section class="card">${contacts.some(c=>c.active)?`<form id="payment">
  <label>From account<select required name="accountReference">${options(accounts,"from")}</select></label>
  <label>Recipient<select required name="beneficiaryReference">${options(contacts,"to")}</select></label>
  <label>Amount (INR)<input required type="number" name="amount" min="0.01" step="0.01" placeholder="0.00"></label>
  ${button("Submit simulated payment")}</form>`:'<a href="#beneficiaries">Add a recipient first →</a>'}</section>
  <aside class="card"><div class="eyebrow">Rules v1</div><h2>What happens next?</h2>
  <p>Amount, recipient history and recent activity determine whether a payment goes through, needs confirmation, waits for review or is rejected.</p>
  <small>Illustrative rules only. Scores are not fraud probabilities.</small></aside></div>`;
  if(user.riskMode==="REQUIRED"){
    const {warnFrom,otpFrom,otpThrough}=user.paymentBands;
    $("main aside").innerHTML=`<div class="eyebrow">Live model scoring</div><h2>How the payment is assessed</h2>
      <p>The model evaluates the amount together with your prior spending and recent activity. Open the receipt to see the score and reasons.</p>
      <p>Scores below ${warnFrom}% normally approve. Scores from ${warnFrom}% to below ${otpFrom}% normally ask for confirmation. Scores from ${otpFrom}% through ${otpThrough}% normally require an email code.</p>
      <p>History can reduce the verification needed for regular spending. Above ${otpThrough}%, blocking also requires rapid activity, a new recipient and an unusually large amount. Otherwise the payment gets confirmation or email verification.</p>
      <p>Estimates are calibrated on synthetic data. Open the receipt for the decision reason.</p>
      ${user.demoInboxUrl?`<a target="_blank" rel="noopener" href="${esc(user.demoInboxUrl)}">Open local demo inbox ↗</a>`:""}`;
  }
  scanner();
  if(!$("#payment"))return;
  bind("#payment",async d=>{
    const slot="pending:"+user.email;
    let saved=JSON.parse(sessionStorage.getItem(slot));
    if(!saved || saved.body!==JSON.stringify(d)){
      saved={body:JSON.stringify(d),key:crypto.randomUUID()};
      sessionStorage.setItem(slot,JSON.stringify(saved));
    }
    const t=await api("payments",d,"POST",saved.key);
    if(!token)return;
    sessionStorage.removeItem(slot);
    history.replaceState(null,"","#history");
    await render();if(token)details(t);
  });
}
async function render(){
  const v=++version;
  dialog.close();
  const page=location.hash.slice(1).split("?")[0]||"dashboard";
  const nav=$(".nav");
  nav.innerHTML="";$("#identity").textContent="";$("#logout").hidden=!token;
  if(!token){auth(page==="register");return}
  main.textContent="Loading…";
  try{
    const current=await api("users/me");
    if(v!==version)return;
    user=current;
    const links=admin()?{dashboard:"Review queue",reviewers:"Reviewers",audit:"Audit log"}:{dashboard:"Overview",accounts:"Accounts",beneficiaries:"Recipients",pay:"Payments",history:"History",insights:"Insights",notifications:"Notifications"};
    if(!links[page] || !Object.hasOwn(links,page)){location.hash="dashboard";return}
    $("#identity").textContent=user.name+" · "+user.email;
    nav.innerHTML=Object.entries(links).map(([id,text])=>`<a href="#${id}" ${page===id?'class="active" aria-current="page"':""}>${text}</a>`).join("");
    if(["notifications","audit"].includes(page)){
      const items=await api(admin()?"admin/audit":"notifications");
      if(v!==version)return;
      main.innerHTML=title(links[page],admin()?"Latest 100 recorded events.":"Your payment updates.")+`<section class="card">${items.map(n=>`<div class="item"><h3>${esc(n.message||n.event)}</h3>${admin()?`<p>${esc(n.detail)} · Actor ${esc(n.actor)}</p>`:""}<small>${date(n.createdAt)} · ${esc(n.transactionId||"Access check")}</small></div>`).join("")||empty("No activity yet.")}</section>`;return;
    }
    if(admin() && page==="reviewers"){
      const items=await api("admin/reviewers");if(v===version)reviewerManagement(items);return;
    }
    if(admin()){
      const pending=await api("admin/fraud-cases");if(v!==version)return;
      accounts=[];contacts=[];rows=pending;
      main.innerHTML=title("Review queue","Held payments await your decision. No money has moved.")+`<section class="card"><h2>${rows.length} pending</h2>${table(rows)}</section>`;return;
    }
    const data=await Promise.all(["accounts","beneficiaries","transactions"].map(path=>api(path)));
    if(v!==version)return;
    [accounts,contacts,rows]=data;
    if(page==="insights"){
      const profile=await api("behavior");
      if(v===version)insights(profile);
    }else if(page==="dashboard")dashboard();
    else if(page==="pay")payment();
    else if(page==="history"){
      main.innerHTML=title("Transaction history","Open a record for its decision and receipt.")+`<section class="card"><label class="filter">Search by recipient, reference or status<input id="filter" type="search"></label><div id="results">${table(rows)}</div></section>`;
      $("#filter").oninput=e=>$("#results").innerHTML=table(rows.filter(t=>[t.id,t.accountReference,t.beneficiaryReference,t.status,recipient(t)].join(" ").toLowerCase().includes(e.target.value.toLowerCase().trim())));
    }else manage(page==="accounts");
  }catch(error){if(v===version)main.textContent="Could not load this page. Refresh to try again."}
}
window.addEventListener("hashchange",render);
$(".nav").onclick=e=>{if(e.target.hash===location.hash)render()};
render();
