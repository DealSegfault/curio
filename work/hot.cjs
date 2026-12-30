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
 await p.click('[data-page=creation]')
 await p.locator('.cr-grid [data-id]').first().click()
 const width=()=>p.inputValue('[data-k=width]')
 const grip=p.locator('[data-corner="1,1"]')
 await grip.waitFor()
 console.log(await p.innerText('#cr-note'),await width())
 async function pull(dx,dy){
 const b=await grip.boundingBox()
 const x=b.x+b.width/2,y=b.y+b.height/2
 await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+dx,y+dy,{steps:6});await p.mouse.up()
 console.log(await width(),await p.innerText('#cr-caption'))
 }
 await pull(-45,-45);await pull(25,25)

 await p.selectOption('[data-k=speed]','2')

 const fs=require('node:fs'),assert=require('node:assert/strict')
 const old=await p.locator('[name=ui-version]').getAttribute('content')
 const orig=await width()
 await p.click('[data-action=letter]')
 await p.fill('[name=texte]','En cours')
 fs.utimesSync('Atelier-Web/public/help.css',new Date(),new Date())
 await p.waitForTimeout(4300)
 assert.equal(await p.inputValue('[name=texte]'),'En cours')
 await p.keyboard.press('Escape')
 await p.waitForEvent('load',{timeout:10000})
 await grip.waitFor()
 assert.notEqual(await p.locator('[name=ui-version]').getAttribute('content'),old)
 assert.equal(await width(),orig)
 assert.equal(await p.inputValue('[data-k=speed]'),'2')
 console.log('Auto reload OK · '+orig)
}finally{await browser?.close();proc.kill()}
})().catch(e=>{console.error(e);process.exit(1)})
