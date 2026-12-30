const element=(tag,text='')=>{
 const el=document.createElement(tag);el.textContent=text;return el
}
const btn=(label,fn)=>{const b=element('button',tr(label));b.onclick=fn;return b}
const root=document.documentElement
const systemLight=media('prefers-color-scheme: light')
function appearance(){
 const mode=root.dataset.theme
 $('theme').value=mode
 root.classList.toggle('light',mode==='light'||mode==='auto'&&systemLight.matches)
}
appearance()
systemLight.onchange=appearance
$('theme').onchange=async e=>{
 const value=e.target.value
 try{await api('theme',{value});root.dataset.theme=value;appearance()}
 catch{appearance();$('notice').textContent=tr('Errore')}
}
let toastTimeout
function toast(text){
 const note=$('notice')
 note.textContent='✓  '+text
 note.classList.add('toast')
 clearTimeout(toastTimeout)
 toastTimeout=setTimeout(()=>{note.classList.remove('toast');if(note.textContent.startsWith('✓'))note.textContent=''},3600)
}
let shownVersion=''
async function checkUpdates(manual=false){
 if(working||document.querySelector('dialog[open]'))return
 let info
 try{info=await api('updates')}
 catch{if(!manual)return;info={error:true}}
 if(!manual&&(!info.latest||shownVersion===info.latest))return
 if(working||document.querySelector('dialog[open]'))return
 $('releaseTitle').textContent=tr(info.latest?'Aggiornamento disponibile':'Aggiornamenti')
 $('releaseVersion').textContent=info.latest?'V '+info.latest:$('build').textContent
 $('notes').textContent=info.error?tr('Verifica non riuscita'):info.latest?info.notes:tr(info.configured?'Versione aggiornata':'Fonte degli aggiornamenti non configurata.')
 if(info.latest)shownVersion=info.latest
 $('release').showModal()
}
$('build').onclick=()=>checkUpdates(true)
$('later').onclick=()=>$('release').close()
setInterval(()=>checkUpdates(),3600000)

let lastDevice='',polling=false,nextFull=0
function deviceUI(info,devices,account){
 const uid=$('uid').value, link=devices[uid]
 const phone=document.querySelector('.phone')
 const product=info?.product||''
 const generation=Number(product.match(/^iPhone(\d+)/)?.[1])
 phone.dataset.shape=info?.family==='iPad'?'tablet':/iPhone (SE|[4-8]\b)/.test(info?.model)?'home':
    generation&&generation<16&&!/14 Pro/.test(info?.model)||/1[67]e/.test(info?.model)?'notch':'island'
 phone.classList.toggle('large',/Max|Plus/.test(info?.model))
 phone.classList.toggle('pro',/Pro/.test(info?.model))
 phone.classList.toggle('air',/Air/.test(info?.model))
 $('metrics').textContent=[info?.battery!=null?'⚡ '+info.battery+'%':'',
   info?.space!=null?(info.space/1e9).toLocaleString(root.lang,{maximumFractionDigits:1})+' '+tr('GB liberi'):''].filter(Boolean).join('   ·   ')
 $('metrics').hidden=!$('metrics').textContent
 $('session').textContent=tr(lastStatus.verified?'Sessione verificata':'Sessione salvata · Verifica alla firma')
 if(lastDevice!==uid){
  lastDevice=uid
  if(active===3&&view==='installed')loadApps()
 }
 $('wifi').disabled=link!=='USB'
}
$('uid').onchange=()=>{showStatus(lastStatus);render()}
$('support').onclick=()=>{
 const link=lastStatus?.devices[$('uid').value]
 const checks=[
  lastStatus?.service===false?'Servizio Apple non disponibile.':'Servizio Apple attivo',
  link==='Network'?'Wi-Fi attivo':link==='USB'?'USB':lastStatus?.service===false?'Avvia Apple Devices e riprova.':'Collega il dispositivo via USB.',
  !identity?'Accesso Apple richiesto.':lastStatus?.verified?'Sessione verificata':'Sessione salvata · Verifica alla firma',
  ready?$('filename').textContent:'Scegli un file IPA']
 $('checks').replaceChildren(...checks.map((s,i)=>element('p',(i+1)+' · '+tr(s))))
 $('diagnostics').showModal()
}
$('dismiss').onclick=()=>$('diagnostics').close()
$('wifi').onclick=()=>{$('diagnostics').close();run('wifi')}
$('verify').onclick=()=>run('verify')
async function detect(force=false){
 if(working||polling)return
 polling=true
 try{
  const fresh=force||Date.now()>nextFull
  if(!fresh&&JSON.stringify(await api('connections'))===JSON.stringify(lastStatus?.devices))return
  if(working)return
  await status(force)
  nextFull=Date.now()+30000
  render()
 }catch{
  if(!working){$('uid').replaceChildren();$('status').textContent=tr('Servizio non disponibile');render();nextFull=0}
 }finally{polling=false}
}
let usbTimer
window.chrome?.webview?.addEventListener('message',e=>{
 if(e.data==='devices'){
  clearTimeout(usbTimer)
  usbTimer=setTimeout(()=>detect(true),320)
 }
})
setInterval(()=>detect(),2000)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)detect(true)})

function preview(meta){
 $('filename').textContent=meta.name
 $('bundle').textContent=[meta.app,meta.version?'v'+meta.version:'',meta.minimum?'iOS '+meta.minimum+'+':'',
  (meta.size/1048576).toFixed(1)+' MB'].filter(Boolean).join(' · ')
 $('fallback').hidden=!!meta.icon
 $('preview').hidden=!meta.icon
 if(meta.icon)$('preview').src=meta.icon
}
function resetPreview(){
 $('filename').textContent=tr('Pacchetto IPA')
 $('bundle').textContent=tr('Trascina qui un file IPA')
 $('preview').hidden=true;$('fallback').hidden=false
}
window.addEventListener('dragover',e=>{
 e.preventDefault()
 if(!working&&e.dataTransfer.types.includes('Files'))$('drop').classList.add('over')
})
window.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('drop').classList.remove('over')})
window.addEventListener('drop',e=>{
 e.preventDefault();$('drop').classList.remove('over')
 if(working||document.querySelector('dialog[open]'))return
 const files=e.dataTransfer.files
 if(files.length!==1||!files[0].name.toLowerCase().endsWith('.ipa')){
  $('notice').textContent=tr('Seleziona un file .ipa.');return
 }
 activate(0);run('upload',{file:files[0]})
})
function renewControls(row,app,devices){
 const renew=btn('Rinnova',()=>run('renewOne',{uid:app.uid,key:app.key}))
 renew.disabled=!devices[app.uid]||!identity
 if(!['Rinnovata','Installata'].includes(app.status)){
  const troubleshoot=btn('Come risolvere',()=>{
   $('notice').textContent=tr(app.status)
   helpFor(Error(app.status),'renewOne')
  })
  row.append(troubleshoot)
 }
 row.append(renew,btn('Disattiva',()=>run('stopOne',{uid:app.uid,key:app.key})))
}
let view='installed',items=[],sequence=0,paint=0
for(const key of ['installed','library','history'])$(key).onclick=()=>{
 view=key;$('search').value='';loadApps()
}
$('search').oninput=drawApps
$('reloadApps').onclick=loadApps
async function loadApps(){
 const seq=++sequence,uid=$('uid').value
 for(const key of ['installed','library','history'])$(key).setAttribute('aria-pressed',view===key)
 items=[];$('results').replaceChildren()
 $('summary').textContent=tr('Ricerca in corso…')
 if(!uid&&view==='installed'){$('summary').textContent=tr('Collega e seleziona un dispositivo');return}
 try{
  const res=await api(view==='installed'?'inventory':'library',{uid})
  if(seq!==sequence||uid!==$('uid').value)return
  items=res.items||res[view==='history'?'history':'packages']
  const extra=view==='installed'?tr('Slot gratuiti stimati')+' · '+(res.slots??'—')+' / 3':''
  $('summary').textContent=[items.length+' '+tr('elementi'),extra].filter(Boolean).join('     ·     ')
  drawApps()
 }catch(e){if(seq===sequence)$('summary').textContent=e.message}
}
function drawApps(){
 const query=$('search').value.toLowerCase(), cycle=++paint, uid=$('uid').value
 const list=$('results'),icons=new Map()
 list.replaceChildren()
 for(const app of items.filter(x=>[x.name,x.app,x.version].join(' ').toLowerCase().includes(query))){
  const row=element('div');row.className='row'
  const img=element('span',(app.name||app.app).slice(0,1).toUpperCase());img.className='app-icon'
  const icon=src=>{if(src){const pic=element('img');pic.alt='';pic.src=src;img.replaceChildren(pic)}}
  icon(app.icon)
  const box=element('div'),desc=element('p')
  box.append(element('strong',app.name||app.app),desc)
  row.append(img,box)
  if(view==='history'){
   desc.textContent=[new Date(app.stamp*1000).toLocaleString(root.lang),app.device,tr(app.action==='renew'?'Rinnovo':'Installazione'),app.result==='ok'?'✓':tr(app.result)].join(' · ')
  }else{
   desc.textContent=[app.version?'v'+app.version:'',app.app].filter(Boolean).join(' · ')
   if(view==='installed'){
    icons.set(app.app,icon)
    if(app.expires){
     const dt=new Date(app.expires)
     const expiry=element('p',tr('Scadenza profilo')+' · '+dt.toLocaleString(root.lang))
     if(dt-Date.now()<86400000)expiry.className='soon'
     box.append(expiry)
    }else if(app.profileDates?.length>1){
     const profiles=element('details')
     profiles.append(element('summary',tr('Più profili · firma attiva incerta')))
     for(const date of app.profileDates)profiles.append(element('p',new Date(date).toLocaleString(root.lang)))
     box.append(profiles)
    }
    if(app.key){
     const renew=btn('Rinnova',()=>run('renewOne',{uid,key:app.key}))
     renew.disabled=!identity
     row.append(renew)
    }
   }else row.append(btn('Scegli IPA',()=>{activate(0);run('reuse',{key:app.key})}))
  }
  list.append(row)
 }
 if(!list.children.length)list.append(element('p',tr('Nessun risultato')))
 if(icons.size)loadIcons(icons,cycle,uid)
}
async function loadIcons(icons,cycle,uid){
 const keys=[...icons.keys()]
 while(keys.length&&cycle===paint&&active===3&&uid===$('uid').value&&!working){
  try{
   const images=await api('icons',{uid,ids:keys.splice(0,12)})
   for(const [key,src] of Object.entries(images))icons.get(key)?.(src)
  }catch{return}
 }
}
run('status').then(()=>checkUpdates())
