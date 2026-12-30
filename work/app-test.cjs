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
 await p.locator('#last').click();await p.waitForTimeout(500)
 for(const x of ['agenda','suivi','essais','creation']){
  await p.locator('[data-page='+x+']').click()
  await p.waitForTimeout(x==='creation'?1800:350)
  console.log(x,await p.locator('#view').innerText().then(x=>x.slice(0,100)),await p.evaluate(()=>document.body.scrollWidth))
  await p.screenshot({path:'work/'+x+'.png'})
 }
 await p.setViewportSize({width:390,height:850})
 for(const x of ['agenda','suivi','essais','creation']){
  await p.locator('[data-page='+x+']').click()
  await p.waitForTimeout(300)
  console.log(x,await p.evaluate(()=>document.body.scrollWidth))
 }
}finally{await browser?.close();proc.kill()}
})().catch(e=>{console.error(e);process.exit(1)})
