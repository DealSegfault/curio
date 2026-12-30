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
 p.setDefaultTimeout(20000)
 await p.click('[data-page=creation]')
 await p.fill('#cr-search','Tinti à New york pnh v0')
 await p.locator('.cr-grid [data-id]').filter({hasText:/Tinti à New york pnh v0/i}).first().click()
 const methods=p.locator('#traceOptions button')
 await methods.filter({hasText:/Contours/}).first().click()
 console.log(await p.innerText('#tracePanel'))
 assert.match(await p.locator('#cr-board image').first().getAttribute('href'),/^data:image/)
 await p.selectOption('[data-k=rotation]','90')
 for(const mode of ['dessin','gravure','decoupe']){
  await p.selectOption('[data-k=type]',mode)
  assert.equal(await p.locator('#checkHold').count(),0)
  assert(await p.isVisible('[data-action=validate]'))
  await p.click('[data-action=center]')
  await p.click('[data-action=validate]')
  await p.waitForSelector('.cr-work:not([aria-busy])')
  const note=await p.innerText('#cr-note')
  console.log(mode,note)
  await p.click('#mediaReport summary')
  const ids=await p.locator('#mediaRows code').allTextContents()
  console.log(ids)
  assert.equal(ids.length,mode==='gravure'?1:4)
  assert(ids.includes('auto_media_thickness'))
  await p.click('#mediaReport summary')
  assert.match(note,/Trajets à vide/)
 }
 await p.reload()
 await p.waitForSelector('#traceOptions button[aria-pressed=true]')
 assert.match(await p.innerText('#traceOptions button[aria-pressed=true]'),/Contours/)
 assert.equal(await p.inputValue('[data-k=rotation]'),'90')
 await p.click('.cr-exact summary')
 assert(await p.isVisible('#posx'))
 await p.click('.cr-paper-settings summary')
 assert(await p.isVisible('#cr-m'))
 for(const width of [1360,390]){
   await p.setViewportSize({width,height:820})
   console.log(width,await p.evaluate(()=>document.documentElement.scrollWidth))
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }
 console.log('OK')
}finally{await browser?.close();proc.kill()}
})().catch(e=>{console.error(e);process.exit(1)})


