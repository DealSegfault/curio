const {chromium}=require('playwright'),cp=require('node:child_process'),path=require('node:path');
(async()=>{
const proc=cp.spawn('node',['Atelier-Web/server.cjs','--no-open'],{env:{...process.env,CURIO_AGENDA_DIR:path.resolve('work/tests-agenda')},windowsHide:true})
proc.stderr.on('data',b=>console.log(b.toString()))
let browser
try{
 const url=await new Promise(r=>proc.stdout.once('data',b=>r(b.toString().trim())))
 browser=await chromium.launch({channel:'msedge',headless:true})
 const p=await browser.newPage({viewport:{width:1360,height:890}})
 p.setDefaultTimeout(7500)
 p.on('pageerror',e=>console.log('error',e.message))
 p.on('console',l=>{if(l.type()==='error')console.log(l.text())})
 await p.goto(url)
 await p.waitForSelector('#day')
 const assert=require('node:assert/strict')
 let reads=0,fail=false
 await p.route('**/api/tool',async r=>{
  const name=r.request().postDataJSON().name
  if(name==='diagnostic_machine'||name==='calibrer_hauteur'){
   if(name==='calibrer_hauteur')reads++
   return r.fulfill({json:{ok:true,result:{windows:{usb_present:true},lecture:{etat_brut:fail?'1':'0',feutre_1_et_2_vide:true}}}})
  }
  assert(!name.startsWith('executer_'))
  return r.continue()
 })
 await p.click('[data-page=creation]')
 const lights=()=>p.locator('.mediaLight.confirmed').count()
 const next=p.locator('.mediaNext')
 await next.dblclick()
 await p.waitForSelector('.mediaNext:has-text("Papier maintenu")')
 assert.equal(reads,1);assert.equal(await lights(),0)
 await next.click();assert.equal(await lights(),1)
 await next.click();await p.waitForSelector('[data-height].confirmed')
 assert.equal(reads,2);assert.equal(await lights(),2)
 await p.click('[data-page=agenda]');await p.click('[data-page=creation]')
 await p.waitForSelector('[data-height].confirmed')
 await p.click('[data-action=cards]')
 await p.selectOption('[data-k=type]','gravure')
 assert.equal(await lights(),0);assert.equal(await p.isVisible('[data-hold]'),false)
 await next.click()
 await p.waitForSelector('.mediaNext:has-text("Mesure terminée")')
 fail=true
 await next.click()
 await p.waitForSelector('.mediaStep:has-text("repos")')
 assert.equal(await lights(),0)
 await p.reload()
 await next.waitFor()
 assert.equal(reads,4)
 assert.equal(await lights(),0)
 console.log('OK',reads)
}finally{await browser?.close();proc.kill()}
})().catch(e=>{console.error(e);process.exit(1)})
