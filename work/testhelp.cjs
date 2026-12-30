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
 for(const width of [1360,390]){
 await p.setViewportSize({width,height:800})
 await p.click('#guideOpen')
 console.log(width,await p.locator('.guideList button').count(),await p.innerText('#guideBox h3'))
 await p.fill('#guideBox input','epaisseur')
 console.log(await p.innerText('#guideBox h3'),await p.evaluate(()=>document.querySelector('#guideBox').scrollWidth<=document.querySelector('#guideBox').clientWidth))
 await p.click('.guideHead button')
 await p.keyboard.press('Control+k')
 await p.waitForSelector('#guideBox[open]')
 await p.keyboard.press('Escape')
 }
 await p.click('[data-page=creation]')
 await p.click('#guideTip')
 console.log(await p.innerText('#guideBox h3'))
}finally{await browser?.close();proc.kill()}
})().catch(e=>{console.error(e);process.exit(1)})
