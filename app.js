const $=id=>document.getElementById(id), tabs=[...document.querySelectorAll('nav button')]
const media=q=>matchMedia('('+q+')'), motion=media('prefers-reduced-motion: reduce'), opaque=media('prefers-reduced-transparency: reduce'), forced=media('forced-colors: active')
function optics(){
 document.body.classList.toggle('optics',!$('opaque').checked&&!opaque.matches&&!forced.matches&&CSS.supports('backdrop-filter','blur(12px) saturate(175%)'))
 document.body.classList.toggle('still',motion.matches||$('motion').checked)
}
for(const key of ['opaque','motion']){
 $(key).checked=localStorage[key]==='true'
 $(key).onchange=()=>{localStorage[key]=$(key).checked;optics()}
}
motion.onchange=opaque.onchange=forced.onchange=optics; optics()
let point=[0,0]
function shine(e){
 if(!document.body.classList.contains('optics')||document.body.classList.contains('still'))return
 if(e.type==='pointermove')point=[e.clientX,e.clientY]
 document.querySelectorAll('.glass').forEach(el=>{
  const r=el.getBoundingClientRect()
  el.style.setProperty('--x',point[0]-r.left+'px')
  el.style.setProperty('--y',point[1]-r.top+scrollY%40+'px')
 })
}
window.onpointermove=window.onscroll=shine
function movePill(x,stretch){
 pill.pos=x
 pill.style.transform='translateX('+x+'px) scale('+(1+stretch)+','+(1-stretch*.45)+')'
}
function spring(el,end){
 cancelAnimationFrame(el.frame)
 let last=performance.now(), x=el.pos||0,v=el.v||0
 function step(now){
  const dt=Math.min(.025,(now-last)/1000);last=now
  // Small integration steps keep the rebound consistent across refresh rates.
  for(let left=dt;left>0;left-=.004){
   const h=Math.min(left,.004)
   v+=((end-x)*420-32*v)*h;x+=v*h
  }
  if(motion.matches||$('motion').checked||Math.abs(x-end)+Math.abs(v)<.08){x=end;v=0}
  else el.frame=requestAnimationFrame(step)
  el.pos=x;el.v=v
  const s=Math.min(.24,Math.abs(v)/4200)
  const t='translateX('+x+'px) scale('+(1+s)+','+(1-s/2)+')'
  if(el===pill)movePill(x,Math.min(.125,Math.abs(v)/7600))
  else el.style.setProperty('--spring',t)
 }
 step(last)
}
const pill=$('pill'), nav=pill.parentElement
const tabWidth=()=>tabs[0].getBoundingClientRect().width
let active=0,drag=null,suppressClick=false
function activate(i){
 active=i
 tabs.forEach((t,j)=>t.setAttribute('aria-pressed',i===j))
 spring(pill,i*tabWidth())
 const sections=['device','renew','account','mine']
 sections.forEach((id,j)=>$(id).hidden=i!==j)
 if(i===3)loadApps()
 $('notice').textContent=''
 $('solutions').hidden=true
}
tabs.forEach((b,i)=>{
 b.onclick=e=>{if(!suppressClick||!e.detail)activate(i)}
 b.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0)return
  suppressClick=false
  drag={id:e.pointerId,start:e.clientX,index:i,moved:false}
  b.setPointerCapture(e.pointerId)
  nav.classList.add('pressed')
 }
})
nav.onpointermove=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const dx=e.clientX-drag.start
 if(!drag.moved&&Math.abs(dx)<4)return
 drag.moved=true
 const w=tabWidth(),x=Math.max(0,Math.min((tabs.length-1)*w,drag.index*w+dx))
 cancelAnimationFrame(pill.frame)
 pill.v=0
 movePill(x,document.body.classList.contains('still')?0:.065)
}
nav.onpointerup=nav.onlostpointercapture=nav.onpointercancel=e=>{
 if(!drag||drag.id!==e.pointerId)return
 nav.classList.remove('pressed')
 const moved=drag.moved
 drag=null
 if(!moved)return
 suppressClick=true
 if(e.type==='pointerup'){
  activate(Math.max(0,Math.min(tabs.length-1,Math.round(pill.pos/tabWidth()))))
  tabs[active].focus({preventScroll:true})
 }else spring(pill,active*tabWidth())
}
window.onresize=()=>spring(pill,active*tabWidth())
const on=id=>$(id).getAttribute('aria-checked')==='true'
let ready=false,working=false,identity="",editing=false
function render(){
 $('poseFiles').disabled=working||!$('uid').value
 $('poseStore').disabled=working||!$('uid').value
 $('poseStore').title=!$('uid').value?tr('Collega e seleziona un dispositivo'):tr('Firma con Apple')
 $('install').disabled=working||!$('uid').value
 $('install').title=!$('uid').value?tr('Collega e seleziona un dispositivo'):!ready?tr('Scegli un file IPA'):on('sign')&&!identity?tr('Configura il tuo account Apple'):tr('Installa sul dispositivo selezionato')
 $('mode').textContent=on('sign')?(identity?tr('Account salvato su questo PC'):tr('Richiede una sessione Apple attiva')):tr('Usa la firma già presente nel file')
 $('automatic').hidden=!on('sign')
 $('toAccount').hidden=!on('sign')||!!identity
 $('profile').hidden=!identity||editing
 $('auth').hidden=!!identity&&!editing
 $('back').hidden=!identity
 $('identity').textContent=identity
 for(const id of ['auto','sign'])spring($(id),on(id)?22:0)
}
for(const id of ['sign','auto'])$(id).onclick=()=>{$(id).setAttribute('aria-checked',!on(id));render()}
$('prefs').onclick=()=>document.getElementById('preferences').showModal()
$('close').onclick=()=>document.getElementById('preferences').close()
async function api(cmd,data={}){
 const res=await fetch('/'+cmd,{method:'POST',headers:{'X-Pose':'__TOKEN__'},body:cmd==='upload'?data.file:JSON.stringify(data)})
 const out=await res.json()
 if(out.error)throw Object.assign(Error(tr(out.error)),{original:out.error})
 return out
}
function displayPhoto(url){
 $('initials').textContent=identity.split('@')[0].split(/[._ -]+/).filter(Boolean).slice(0,2).map(s=>s[0]).join('').toUpperCase()||'P'
 $('initials').hidden=!!url
 $('picture').hidden=$('removePhoto').hidden=!url
 if(url)$('picture').src=url
 else $('picture').removeAttribute('src')
 $('choosePhoto').textContent=url?tr('Cambia foto locale'):tr('Scegli foto locale')
}
async function loadPhoto(image){
 const account=identity
 try{
  const result=await api('photo',{account,image})
  if(account===identity)displayPhoto(result.photo)
 }catch(e){$('notice').textContent=e.message}
}
$('avatar').onclick=$('choosePhoto').onclick=()=>$('photoFile').click()
$('removePhoto').onclick=()=>loadPhoto('')
$('photoFile').onchange=async e=>{
 const file=e.target.files[0], account=identity
 e.target.value=''
 if(!file)return
 try{
  if(file.size>20000000||!['image/png','image/jpeg','image/webp'].includes(file.type))throw Error()
  const bitmap=await createImageBitmap(file)
  const c=document.createElement('canvas'),s=Math.min(bitmap.width,bitmap.height)
  c.width=c.height=256
  c.getContext('2d').drawImage(bitmap,(bitmap.width-s)/2,(bitmap.height-s)/2,s,s,0,0,256,256)
  bitmap.close()
  if(account===identity)await loadPhoto(c.toDataURL('image/jpeg',.92).split(',')[1])
 }catch{$('notice').textContent=tr('Scegli una foto JPEG, PNG o WebP fino a 20 MB.')}
}
let lastStatus
async function status(refresh=false){
 lastStatus=await api('status',{refresh})
 showStatus(lastStatus)
}
function showStatus({devices,apps,account,models={}}){
 if(identity!==account){
  identity=account;editing=false;displayPhoto('');if(account)loadPhoto();$('email').value=account;$('password').value=''
 }
 const u=$('uid'),old=u.value,keys=Object.keys(devices)
 u.replaceChildren(...keys.map(k=>new Option((models[k]?.model||devices[k])+' · '+k.slice(-6),k)))
 if(keys.includes(old))u.value=old; else if(keys.length>1 || (old && keys.length))u.selectedIndex=-1
 u.hidden=keys.length<2 && (!keys.length || !!u.value)
 const info=models[u.value]
 deviceUI(info,devices,account)
 $('device').classList.toggle('tablet',info?.family==='iPad')
 $('title').textContent=info?.model|| (keys.length?(u.value?tr('Dispositivo rilevato'):tr('Scegli un dispositivo')):tr('Collega il tuo iPhone'))
 $('status').textContent=keys.length?(u.value?'●  '+devices[u.value]:tr('Scegli un dispositivo')):tr('Nessuna connessione')
 const system=info?.family==='iPad'?'iPadOS':info?.family==='iPhone'?'iOS':tr('Versione')
 $('version').hidden=!info?.version
 $('version').textContent=info?.version?system+' '+info.version:''
 $('hint').textContent=keys.length?(info?.name||(info?'':u.value?tr('Sblocca e autorizza il dispositivo per leggere il modello.'):'')):tr('Sbloccalo, collegalo via USB e autorizza questo PC.')
 $('list').replaceChildren()
 $('check').disabled=$('stop').disabled=!apps.length
 if(!apps.length)$('list').textContent=tr('Nessun rinnovo attivo.')
 for(const app of apps){
  const row=document.createElement('div')
  row.className='row'
  const box=document.createElement('div'),detail=document.createElement('p')
  box.textContent=app.name+' · '+app.id
  detail.textContent=tr(app.status)+' · '+tr('Prossimo tentativo')+' '+app.date
  box.append(detail);row.append(box);renewControls(row,app,devices);$('list').append(row)
 }
}
let timer,revision=0
async function progress(id){
 try{
  const s=await api('progress')
  if(id!==revision)return
  $('phase').textContent=(tr(s.label)||tr('Completamento…'))+(s.percent==null?'':' · '+s.percent+'%')
  if(s.percent==null)$('bar').removeAttribute('value')
  else $('bar').value=s.percent
  $('challenge').hidden=!s.prompt
  $('bar').hidden=!!s.prompt
  $('code').hidden=$('resend').hidden=s.prompt!=='code'
  $('team').hidden=s.prompt!=='team'
  if(s.prompt==='team'&&$('team').options.length!==s.options.length)
   $('team').replaceChildren(...s.options.map(t=>new Option(t,t.split(':')[0])))
 }catch{}
 if(id===revision)timer=setTimeout(()=>progress(id),350)
}
async function reply(answer){
 try{
  await api('reply',{answer})
  $('challenge').hidden=true;$('code').value='';$('problem').textContent=''
 }catch(e){$('problem').textContent=e.message}
}
$('task').oncancel=e=>e.preventDefault()
$('challenge').onsubmit=e=>{e.preventDefault();reply($('code').hidden?$('team').value:$('code').value.trim())}
$('cancel').onclick=()=>reply('cancel')
$('resend').onclick=()=>reply('r')
function helpFor(error,cmd){
 const msg=error.original||error.message
 const box=$('solutions')
 box.replaceChildren()
 const offer=(title,fn)=>box.append(btn(title,fn))
 if(/annullata/i.test(msg)){box.hidden=true;return}
 if(/Sessione scaduta|Accesso Apple|Account cambiato|accettato i dati/i.test(msg)){
  offer('Account',()=>{activate(2);if(identity)$('reauth').click()})
 }else if(/Limite app|Spazio insufficiente/.test(msg)){
  offer('Le mie app',()=>{activate(3);$('installed').click()})
 }else if(/certificat|Profilo non valido/i.test(msg)){
  offer('Account',()=>activate(2))
  if(identity)offer('Verifica sessione',()=>run('verify'))
 }else if(/PoseStore non disponibile|PoseStore non valido|file|IPA|Archivio|eseguibile|Info.plist/i.test(msg)){
  offer('Scegli IPA',()=>{activate(0);run('select')})
 }else if(/rinnov|sessione Apple/i.test(msg)){
  offer('Rinnovi',()=>activate(1))
 }else{
  offer('Wi-Fi e diagnosi',()=>$('support').click())
  offer('Aggiorna',()=>run('status'))
 }
 if(['poseRequests','poseFiles','verify'].includes(cmd))offer('Riprova',()=>run(cmd,{uid:$('uid').value}))
 box.hidden=!box.childElementCount
 if(!box.hidden)requestAnimationFrame(()=>box.scrollIntoView({block:'nearest'}))
}
function showRequests(res,uid){
 $('noRequests').hidden=!!res.requests.length
 $('queue').replaceChildren(...res.requests.map(r=>{
  const row=element('div');row.className='row'
  row.append(element('strong',r.app))
  if(!r.key||r.done)row.append(element('p',tr(r.done?'Già rinnovata':'Installa prima dal Loader')))
  else row.append(btn(identity?'Rinnova':'Account',()=>{
   $('requested').close()
   if(!identity)return activate(2)
   if(uid!==$('uid').value){$('notice').textContent=tr('Collega e seleziona un dispositivo');return}
   run('renewOne',{uid,key:r.key})
  }))
  return row
 }))
 $('task').close()
 $('requested').showModal()
}
async function run(cmd,data={}){
 if(working)return
 working=true;render()
 $('notice').textContent=''
 $('solutions').hidden=true
 try{
  if(cmd!=='status'){
   $('phase').textContent=tr('Preparazione…')
   $('bar').hidden=false;$('bar').removeAttribute('value')
   $('challenge').hidden=true;$('problem').textContent='';$('code').value=''
   $('task').showModal()
   const id=++revision
   timer=setTimeout(()=>progress(id),200)
   const res=await api(cmd,{uid:$('uid').value,auto:on('auto'),...data})
   if(cmd==='login'||cmd==='logout')editing=false
   if(cmd==='poseRequests')showRequests(res,data.uid)
   if(cmd==='poseFiles'){
    $('sharedEmpty').hidden=!!res.files.length
    $('sharedList').replaceChildren(...res.files.map(name=>{
     const b=document.createElement('button')
     b.textContent=name.slice(5,-69)+' · '+name.slice(-68,-56)
     b.title=name
     b.onclick=()=>{
      $('sharedFiles').close()
      if(data.uid!==$('uid').value){$('notice').textContent=tr('Collega e seleziona un dispositivo');return}
      run('poseImport',{uid:data.uid,name})
     }
     return b
    }))
    $('task').close()
    $('sharedFiles').showModal()
   }
   if(res.app){ready=true;preview(res)}
   $('notice').textContent=cmd==='login'?tr('Accesso Apple riuscito.'):res.ok?tr('Operazione completata.'):''
   if(res.report){
    const {renewed,waiting,errors}=res.report
    $('notice').textContent=renewed+waiting+errors===0?tr('Nessun rinnovo in scadenza'):
     [tr('Rinnovate')+' '+renewed,tr('Dispositivo assente')+' '+waiting,tr('Errori')+' '+errors].join(' · ')
    if(waiting||errors)helpFor(Error('device'),cmd)
   }
  }
  await status(cmd==='status'||cmd==='wifi')
  if(['posestore','installa','firmata','renewOne','wifi','verify','stopOne'].includes(cmd))toast(tr('Operazione completata.'))
  if(active===3)loadApps()
 }catch(e){
  $('notice').textContent=e.message
  helpFor(e,cmd)
  if(['select','reuse','upload'].includes(cmd)){ready=false;resetPreview()}
  if(cmd==='verify')$('session').textContent=tr('Verifica non riuscita')
  if(cmd==='status'){$('uid').replaceChildren();$('status').textContent=tr('Servizio non disponibile')}
 }finally{revision++;clearTimeout(timer);$("task").close();working=false;render()}
}
$('refresh').onclick=()=>run('status')
$('pick').onclick=()=>run('select')
$('toAccount').onclick=()=>tabs[2].click()
$('reauth').onclick=()=>{editing=true;$('email').value=identity;render()}
$('back').onclick=()=>{editing=false;$('password').value='';render()}
$('auth').onsubmit=e=>{
 e.preventDefault()
 const password=$('password').value;$('password').value=''
 run('login',{email:$('email').value,password})
}
$('logout').onclick=()=>{if(confirm(tr('Uscire dall’account Apple salvato?')))run('logout')}
$('stop').onclick=()=>confirm(tr('Disattivare tutti i rinnovi automatici?'))&&run('stop')
$('requests').onclick=()=>run('poseRequests',{uid:$('uid').value})
$('check').onclick=()=>run('rinnova')
$('poseFiles').onclick=()=>run('poseFiles',{uid:$('uid').value})
$('poseStore').onclick=()=>{
 if(!identity)return activate(2)
 if(!on('sign')){$('sign').click();$('notice').textContent=tr('PoseStore richiede la firma Apple. Premi di nuovo Installa PoseStore per confermare.');return}
 const auto=on('auto')
 if(auto&&!confirm(tr('Avviare il controllo orario anche agli accessi successivi a Windows?')))return
 run('posestore',{auto})
}
$('install').onclick=()=>{
 if(!ready)return run('select')
 if(on('sign')&&!identity)return activate(2)
 if(!on('sign')||!on('auto')||confirm(tr('Avviare il controllo orario anche agli accessi successivi a Windows?')))run(on('sign')?'installa':'firmata')
}
$('language').onchange=async e=>{
 const select=e.target,language=select.value
 select.disabled=true
 try{
  await api('language',{language})
  document.documentElement.lang=language
  translatePage()
  $('notice').textContent=''
 $('solutions').hidden=true
  if(lastStatus)showStatus(lastStatus)
  $('choosePhoto').textContent=tr($('picture').hidden?'Scegli foto locale':'Cambia foto locale')
  render()
  if(active===3)loadApps()
 }catch{
  select.value=document.documentElement.lang
  $('notice').textContent=tr('Salvataggio lingua non riuscito.')
 }finally{select.disabled=false}
}
