import manual from './guide-data.js'

const chapters = manual.split(/^#{2,3} /m).slice(1).map(block=>{
  const [title,...lines]=block.trim().split(/\r?\n/)
  return {title,body:lines.join('\n').trim().replace(/\*\*|`/g,'')}
})
const tips = {
  2:'Pour retrouver un projet, choisissez « Dernier jour d’activité ».',
  4:'Choisissez un motif, puis vérifiez sa taille sur la feuille.',
  5:'Déplacez chaque motif sur la feuille pour garder de la place pour les suivants.',
  6:'Vérifiez les marges autour de chaque motif avant de valider le plan.',
  7:'Analysez le plan après chaque changement de placement.',
  8:'Pour comparer deux essais, changez un seul réglage à la fois.',
  9:'Après la mesure, distinguez ce que vous avez observé de ce que le logiciel a reçu.',
  10:'Notez le support, la pression, la vitesse et le résultat de chaque essai.',
  11:'Consultez les limites du témoin de découpe avant de préparer votre essai.',
  12:'Vérifiez l’état du travail avant d’interpréter la progression affichée.',
  13:'Une détection USB confirme la présence de la Curio, sans confirmer une mesure.'
}
const bar=document.createElement('div')
bar.id='guideBar'
bar.innerHTML='<button id="guideOpen" aria-haspopup="dialog">?  Manuel <kbd>Ctrl K</kbd></button><button id="guideTip" aria-haspopup="dialog"></button>'
document.querySelector('#view').before(bar)
const dialog=document.createElement('dialog')
dialog.id='guideBox'
dialog.setAttribute('aria-labelledby','guideTitle')
dialog.innerHTML='<div class="guideHead"><h2 id="guideTitle">Manuel de l’atelier</h2><button aria-label="Fermer le manuel">Fermer ×</button></div><input type="search" aria-label="Rechercher dans le manuel" placeholder="Rechercher un geste, un réglage, une panne…"><div class="guideCols"><div class="guideList"></div><article tabindex="0"></article></div>'
document.body.append(dialog)
const input=dialog.querySelector('input'), list=dialog.querySelector('.guideList'), article=dialog.querySelector('article')
const tip=bar.querySelector('#guideTip')
let current
function context(i){
  if(current===i)return
  current=i
  tip.textContent=tips[i]
  tip.title='Lire le manuel · '+chapters[i].title
}
function page(){
  return ({agenda:2,creation:5,essais:8,suivi:12})[document.querySelector('nav [aria-current]')?.dataset.page]??8
}
new MutationObserver(()=>context(page())).observe(document.querySelector('nav'),{attributes:true,subtree:true,attributeFilter:['aria-current']})
context(page())
const controls=[
  ['#device',13],['#height,#avant,#apres',9],['#pression,#vitesse',10],
  ['[data-action="analyse"],[data-action="svg"]',7],['[data-action="validate"],.cr-params',6],
  ['[data-action="letter"],.cr-grid',4],['#cr-board,.cr-tools',5]
]
for(const event of ['pointerover','focusin'])document.addEventListener(event,e=>{
  if(e.target.closest('#guideBar,dialog'))return
  const match=controls.find(([selector])=>e.target.closest(selector))
  if(match)context(match[1])
  else if(e.target.closest('#view button,#view input,#view select'))context(page())
})
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
const aliases=[['pression','force','puissance'],['hauteur','epaisseur','profondeur','calibrage'],['placer','placement','deplacer','position'],['usb','connexion','detectee']]
function render(){
  const terms=norm(input.value).split(/[^a-z0-9]+/).filter(Boolean)
  const results=chapters.map(({title,body},i)=>{
    const heading=norm(title), text=norm(body)
    let score=0
    for(const word of terms){
      if(i===9 && ['epaisseur','profondeur','calibrage'].includes(word))score+=6
      else if(heading.includes(word))score+=5
      else if(text.includes(word))score+=2
      else if(aliases.some(group=>group.includes(word)&&group.some(w=>(heading+' '+text).includes(w))))score++
      else return null
    }
    return {i,score}
  }).filter(Boolean).sort((a,b)=>b.score-a.score)
  list.replaceChildren()
  article.replaceChildren()
  if(!results.length){article.textContent='Aucun résultat. Essayez « marges », « hauteur » ou « USB ».';return}
  for(const {i} of results){
    const button=document.createElement('button')
    button.textContent=chapters[i].title
    button.onclick=()=>{
      list.querySelector('[aria-current]')?.removeAttribute('aria-current')
      button.setAttribute('aria-current','true')
      const h=document.createElement('h3')
      h.textContent=chapters[i].title
      article.replaceChildren(h)
      const parts=chapters[i].body.split(/\n\s*\n/).filter(Boolean)
      if(!parts.length)parts.push('Consultez les rubriques suivantes dans le sommaire.')
      for(const part of parts){
        const p=document.createElement('p')
        p.textContent=part.replace(/^- /gm,'• ')
        article.append(p)
      }
      article.scrollTop=0
      if(terms.length)Array.from(article.querySelectorAll('p')).find(p=>terms.some(t=>norm(p.textContent).includes(t)))?.scrollIntoView({block:'nearest'})
    }
    list.append(button)
  }
  const active=list.children[terms.length?0:current]
  active.click()
  active.scrollIntoView({block:'nearest'})
}
function openGuide(){
  input.value=''
  dialog.showModal()
  render()
  input.focus()
}
bar.querySelector('#guideOpen').onclick=tip.onclick=openGuide
dialog.querySelector('button').onclick=()=>dialog.close()
input.oninput=render
document.addEventListener('keydown',e=>{
  if(e.key==='F1'||((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k')){
    e.preventDefault()
    if(dialog.open)input.select()
    else if(!document.querySelector('dialog[open]'))openGuide()
  }
})

