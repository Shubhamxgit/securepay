import {money} from "./wallet.mjs";
let data={accounts:[],beneficiaries:[],transactions:[]};
async function api(path, body) {
  const response=await fetch("/api/demo/"+path, body===undefined ? {} : {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
  });
  if(!response.ok) {
    const error=await response.json().catch(()=>({}));
    throw Error(error.message || "Unable to complete the request.");
  }
  return response.json();
}
async function refresh() {
  const [accounts, beneficiaries, payments]=await Promise.all([api("accounts"),api("beneficiaries"),api("payments")]);
  data={accounts:accounts.map(a=>({id:a.reference,name:a.name,balance:a.balance})),
    beneficiaries:beneficiaries.map(b=>({id:b.reference,reference:b.reference,name:b.name})),
    transactions:payments.map(t=>({id:t.id,date:t.createdAt.slice(0,10),name:t.beneficiaryName,amount:t.amount,type:"Debit",account:t.accountReference}))};
}
const main = document.querySelector("#main");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const title = (eyebrow, heading, sub) => `<div class="eyebrow">${eyebrow}</div><h1>${heading}</h1><p class="sub">${sub}</p>`;
const table = rows => rows.length ? `<div class="tablewrap"><table><thead><tr><th>Date</th><th>Particulars</th><th>Type</th><th class="money">Amount</th><th>Receipt</th></tr></thead><tbody>${rows.map(t=>`<tr><td>${esc(t.date)}</td><td>${esc(t.name)}</td><td><span class="pill">${esc(t.type)}</span></td><td class="money">${money(t.amount)}</td><td><button class="secondary" data-payment="${esc(t.id)}">Details</button></td></tr>`).join("")}</tbody></table></div>` : '<p class="empty">No matching payments. <a href="#pay">Make a payment</a></p>';
const option = (id, label) => `<option value="${esc(id)}">${esc(label)}</option>`;
const accountOptions = () => data.accounts.map(a=>option(a.id,a.name+" · "+a.id+" · "+money(a.balance))).join("");
const beneficiaryOptions = () => data.beneficiaries.map(b=>option(b.id,b.name+" · "+b.id)).join("");
let toastTimer;
function toast(message) {
  const el=document.querySelector("#toast"); el.textContent=message;
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>el.textContent="",3500);
}
let saving = false;
function bindForm(id, path, payload, message) {
  const form = document.getElementById(id);
  form.onsubmit = async event => {
    event.preventDefault();
    if (saving) return;
    saving = true;
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      await api(path, payload(new FormData(form)));
    } catch (error) {
      toast(error instanceof TypeError ? "Connection lost. Reload and check activity before retrying." : error.message);
      saving = false;
      button.disabled = false;
      return;
    }
    try {
      await refresh();
      if (id === "payment" && form.isConnected) location.hash = "history";
      render();
      toast(message);
    } catch {
      main.innerHTML = '<div class="note">Saved successfully. Reload to see the updated wallet.</div>';
    } finally {
      saving = false;
    }
  };
}
function render() {
  const page=location.hash.slice(1).split("?")[0]||"dashboard";
  document.querySelectorAll(".nav a").forEach(a=>{a.classList.toggle("active",a.hash==="#"+page); if(a.hash==="#"+page)a.setAttribute("aria-current","page"); else a.removeAttribute("aria-current");});
  if(page==="dashboard") {
    const a=data.accounts.find(a=>a.id==="SP100284") || data.accounts[0];
    main.innerHTML=title("Personal banking","Welcome, Ananya","Here is your account overview.")+`<div class="grid"><section><div class="card balance"><div class="label">Available balance · ${esc(a.name)}</div><div class="amount">${money(a.balance)}</div><small>Account reference &nbsp; ${esc(a.id)}</small><a class="send" href="#pay?from=${encodeURIComponent(a.id)}">Make a payment ↗</a></div><div class="card"><h2>Recent transactions</h2>${table(data.transactions.slice(0,5))}<p><a href="#history">View transaction history →</a></p></div></section><aside><div class="card"><h2>Quick services</h2><div class="quick"><a href="#pay"><b>↗</b>Pay</a><a href="#accounts"><b>▤</b>Accounts</a><a href="#beneficiaries"><b>＋</b>Recipients</a><a href="#history"><b>≡</b>History</a></div></div><div class="card"><div class="eyebrow">Your accounts</div><h2>Account summary</h2>${data.accounts.map(a=>`<div class="item"><h3>${esc(a.name)}</h3><span class="muted">${esc(a.id)}</span><div class="money">${money(a.balance)}</div></div>`).join("")}</div></aside></div>`;
  } else if(page==="accounts") {
    main.innerHTML=title("Personal banking","Accounts","View and create simulated accounts.")+`<div class="grid"><section>${data.accounts.map(a=>`<section class="card"><h2>${esc(a.name)}</h2><p class="muted">${esc(a.id)}</p><div class="amount">${money(a.balance)}</div><a href="#pay?from=${encodeURIComponent(a.id)}">Make a payment →</a></section>`).join("")}</section><aside class="card"><h2>Open a demo account</h2><p class="muted">New accounts start with a zero balance.</p><form id="account"><label>Account name<input name="name" maxlength="80" required placeholder="Travel savings"></label><button class="primary">Create account</button></form></aside></div>`;
    bindForm("account","accounts",f=>({name:f.get("name")}),"Demo account created.");
  } else if(page==="pay") {
    main.innerHTML=title("Money movement","Make a payment","Transfer a simulated amount to a listed beneficiary.")+`<div class="note">Academic demonstration only. Do not enter real banking details.</div><section class="card"><h2>Payment details</h2><form id="payment"><label>From account<select name="account">${accountOptions()}</select></label><label>Beneficiary<select name="beneficiary" required>${beneficiaryOptions()}</select></label><label>Amount (INR)<input name="amount" type="number" min="0.01" step="0.01" required placeholder="0.00"></label><button class="primary">Submit simulated payment</button></form></section>`;
    const from = new URLSearchParams(location.hash.split("?")[1]).get("from") || "SP100284";
    if (data.accounts.some(a=>a.id===from)) document.querySelector("[name=account]").value=from;
    bindForm("payment","payments",f=>({accountReference:f.get("account"),beneficiaryReference:f.get("beneficiary"),amount:f.get("amount")}),"Simulated payment recorded.");
  } else if(page==="beneficiaries") {
    main.innerHTML=title("Payments","Beneficiaries","Manage fictional recipient references for this demo.")+`<div class="grid"><section class="card"><h2>Saved recipients</h2>${data.beneficiaries.map(b=>`<div class="item"><h3>${esc(b.name)}</h3><span class="muted">${esc(b.reference)}</span></div>`).join("")}</section><section class="card"><h2>Add beneficiary</h2><form id="beneficiary"><label>Name<input name="name" required maxlength="80"></label><label>Simulated reference<input name="reference" required pattern="[Ss][Pp][0-9]{6}" title="SP followed by six digits" placeholder="SP200123" maxlength="8"></label><button class="primary">Add recipient</button></form></section></div>`;
    bindForm("beneficiary","beneficiaries",f=>({name:f.get("name"),reference:String(f.get("reference")).toUpperCase()}),"Beneficiary added.");
  } else if(page==="history") {
    main.innerHTML=title("Statements","Transaction history","Review recorded simulated activity.")+`<section class="card"><div class="headrow"><h2>All transactions</h2></div><label class="filter">Filter by recipient or account<input id="filter" placeholder="Search transactions"></label><div id="results">${table(data.transactions)}</div></section>`;
    document.querySelector("#filter").oninput=e=>{const q=e.target.value.trim().toLowerCase();document.querySelector("#results").innerHTML=table(data.transactions.filter(t=>(t.name+" "+t.account).toLowerCase().includes(q)));};
  } else if(page==="notifications") {
    main.innerHTML=title("Activity","Notifications","Payment notices from the demonstration wallet.")+'<section class="card" id="notices">Loading notices…</section>';
    api("notifications").then(rows=>{const el=document.querySelector("#notices");if(el)el.innerHTML=rows.length?rows.map(n=>`<div class="item"><h3>${esc(n.message)}</h3><span class="muted">${esc(n.createdAt.slice(0,10))}</span></div>`).join(""):'<p class="empty">No notifications yet.</p>';}).catch(e=>{const el=document.querySelector("#notices");if(el)el.textContent=e.message;});
  } else if(page==="admin") {
    const total=data.transactions.reduce((sum,t)=>sum+t.amount,0);
    main.innerHTML=title("Operations","Activity overview","Read-only view of the demonstration ledger.")+`<div class="stats"><section class="card"><div class="label">Accounts</div><div class="stat">${data.accounts.length}</div></section><section class="card"><div class="label">Recipients</div><div class="stat">${data.beneficiaries.length}</div></section><section class="card"><div class="label">Payments recorded</div><div class="stat">${data.transactions.length}</div></section><section class="card"><div class="label">Total payments</div><div class="stat">${money(total)}</div></section></div><section class="card"><h2>Ledger activity</h2>${table(data.transactions)}</section>`;
  } else { location.hash="dashboard"; }
}
document.querySelector("#notice").onclick=()=>{location.hash="notifications";};
document.addEventListener("click",async e=>{
  const button=e.target.closest("[data-payment]");
  if(!button)return;
  try {
    const p=await api("payments/"+encodeURIComponent(button.dataset.payment));
    const dialog=document.querySelector("#receipt");
    dialog.querySelector(".receipt-body").innerHTML=`<h2>Payment receipt</h2><p class="amount">${money(p.amount)}</p><dl><dt>Recipient</dt><dd>${esc(p.beneficiaryName)} · ${esc(p.beneficiaryReference)}</dd><dt>Account</dt><dd>${esc(p.accountReference)}</dd><dt>Date</dt><dd>${esc(p.createdAt.slice(0,10))}</dd><dt>Reference</dt><dd>${esc(p.id)}</dd></dl>`;
    dialog.showModal();
  } catch(err){toast(err.message);}
});
window.addEventListener("hashchange",()=>{if(data.accounts.length)render();});
refresh().then(render).catch(e=>{main.innerHTML='<div class="note">The demo data service is unavailable. Check the Spring application and its database connection.</div>';});
