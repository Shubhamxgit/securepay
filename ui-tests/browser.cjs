const {chromium}=require("playwright"),assert=require("node:assert/strict");
(async()=>{
if(process.env.SECUREPAY_TEST_URL!=='http://127.0.0.1:18083')throw Error("Use the disposable QA stack.");
const b=await chromium.launch();
try{
const page=await b.newPage({viewport:{width:1366,height:900}});
page.setDefaultTimeout(6000);
page.on("pageerror",e=>console.error(e.message));
const click=s=>page.locator(s).first().click();
const text=t=>page.getByText(t,{exact:true}).first().waitFor();
const fill=(n,v)=>page.locator('[name="'+n+'"]').fill(v);
const login=async admin=>{
 await fill('email',(admin?'reviewer':'ananya')+'@securepay.invalid');
 await fill('password',process.env[admin?'REVIEW_PASSWORD':'DEMO_PASSWORD']);
 await click('#auth button');await text(admin?'Review queue':'Overview');
};
await page.goto(process.env.SECUREPAY_TEST_URL);
await login(false);
await page.waitForSelector('.send');
await click('.nav a[href="#pay"]');
await fill('text','http://192.0.2.1/');
await click('#check button');
await page.locator('#finding').getByText(/Unencrypted/).waitFor();
await page.fill('#check [name=text]','');
const qr=require('child_process').execFileSync('docker',['exec','securepay-qa-risk-1','python','-c','import sys,qrcode;qrcode.make("https://example.invalid").save(sys.stdout.buffer,format="PNG")']);
await page.setInputFiles('#qr',{name:'qr.png',mimeType:'image/png',buffer:qr});
await click('#check button');
await page.locator('#finding').getByText(/example.invalid/).waitFor();
for(const [amount,status] of [['250','COMPLETED'],['5000','VERIFY'],['20000','ON HOLD'],['50000','REJECTED']]){
 await click('.nav a[href="#pay"]');await fill('amount',amount);
 await click('#payment button');await page.locator('dialog .pill').getByText(status,{exact:true}).or(page.locator('dialog .pill').filter({hasText:status})).first().waitFor();
 if(status==='VERIFY')await click('#decision .primary');
 else await click('dialog form[method=dialog] button');
 await page.waitForSelector('dialog',{state:'hidden'});
}
await click('#logout');await login(true);
await page.waitForSelector('button[data-id]');

await click('button[data-id]');await fill('reason','Illustrative review');await click('#decision .primary');
await page.waitForSelector('dialog',{state:'hidden'});
await click('[href="#audit"]');await text('REVIEWED');
await click('#logout');await login(false);
await click('a[href="#insights"]');
await page.waitForSelector('.explain meter');
assert.equal(await page.locator('.explain meter').first().getAttribute("value"),'90');
await page.setViewportSize({width:360,height:780});
for(const path of ['dashboard','accounts','beneficiaries','pay','history','insights','notifications']){
 await click('.nav a[href="#'+path+'"]');await page.waitForSelector('main h1');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),path);
}
await click('#logout');await click('a[href="#register"]');
await fill('name','Mobile Demo');await fill('email',require("crypto").randomUUID()+'@example.invalid');
await fill('password',require("crypto").randomUUID());await click('#auth button');
await text('Welcome, Mobile Demo');
console.log("Browser passed");
}finally{await b.close()}
})()
