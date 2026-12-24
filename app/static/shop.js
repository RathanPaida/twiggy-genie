const $=id=>document.getElementById(id)
function add(parent,tag,text,cls=''){
  const el=document.createElement(tag)
  el.textContent=text
  el.className=cls
  parent.append(el)
  return el
}
let renewing
async function api(path,body,method=body?'POST':'GET',retry=true){
  const res=await fetch('/api/'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  if(res.status===401&&retry&&!['login','signup','refresh'].includes(path)){
    renewing??=api('refresh',{},'POST',false).finally(()=>renewing=null)
    await renewing
    return api(path,body,method,false)
  }
  if(res.headers.get('content-type')?.includes('text/event-stream'))return res
  const data=await res.json()
  if(!res.ok)throw Object.assign(Error(Array.isArray(data.detail)?data.detail[0].msg:data.detail),{code:data.code})
  return data
}
function showError(err){
  if($('panel').open)$('problem').textContent=err.message
  else $('errorBar').textContent=err.message
}
function run(fn){return async e=>{
  e?.preventDefault()
  $('problem').textContent=$('errorBar').textContent=''
  try{await fn(e)}catch(err){showError(err)}
}}
let profileData,basketData,tracking,partial
let login=false
$('switch').onclick=()=>{
  login=!login
  for(const id of ['prefs','allergy','limit']){
    $(id).hidden=login
    $(id).querySelectorAll('input,select').forEach(field=>field.disabled=login)
  }
  $('title').textContent=login?'Welcome back':'Create an account'
  $('enter').textContent=login?'Sign in →':'Start chatting →'
  $('switch').textContent=login?'Create a new account':'Already registered? Sign in'
  $('notice').textContent=''
}
$('auth').onsubmit=async e=>{
  e.preventDefault()
  const data=Object.fromEntries(new FormData(e.target))
  data.budget=Number(data.budget)||null
  data.allergens=(data.allergens||'').split(',').map(s=>s.trim()).filter(Boolean)
  $('enter').disabled=true
  try{await start(await api(login?'login':'signup',data))}
  catch(err){$('notice').textContent=err.message}
  finally{$('enter').disabled=false}
}
async function start(profile){
  if(!profile)try{profile=await api('profile')}catch{return}
  $('welcome').hidden=true
  $('shop').hidden=false
  profileData=profile
  $('account').textContent=profile.city+' · '
  add($('account'),'button','Sign out','link').onclick=async()=>{stopVoice();await api('logout',{});location.reload()}
  $('preferences').textContent=[profile.diet,...profile.allergens.map(a=>'No '+a),profile.budget?'₹'+profile.budget+' budget':''].filter(Boolean).join(' · ')
  const [basket,history]=await Promise.all([api('cart'),api('chat')])
  cart(basket)
  for(const msg of history.messages)line(msg.content,msg.role==='user'?'me':'')
  const latest=(await api('orders')).find(o=>!['CANCELLED','DELIVERED'].includes(o.status))
  if(latest)followOrder(latest.order_id)
}
function cart(data){
  basketData=data
  const host=data.host_user_id===data.viewer_id
  const shared=!!data.share_code||!host||Object.keys(data.shares||{}).length>1
  $('cart').classList.toggle('empty',!data.items.length)
  $('groupCode').textContent=data.share_code?'Invite · '+data.share_code:shared?'Shared with host '+data.host_user_id:''
  $('items').textContent=data.restaurant||'Nothing here yet'
  for(const item of data.items){
    const row=add($('items'),'div','','row')
    add(row,'span',item.quantity+' × '+item.name)
    add(row,'b','₹'+item.price*item.quantity)
    if(shared)add(row,'small','Member '+item.added_by_user_id)
    if(item.added_by_user_id!==data.viewer_id){
      if(item.note)add(row,'small',item.note)
      continue
    }
    const controls=add(row,'div','','controls')
    const edit=async(quantity,note)=>cart(await api('cart',{dish_id:item.dish_id,mode:'set',quantity,note}))
    for(const [label,delta] of [['−',-1],['+',1]]){
      const button=add(controls,'button',label)
      button.setAttribute('aria-label',(delta<0?'Decrease ':'Increase ')+item.name)
      button.disabled=item.quantity+delta>20
      button.onclick=run(()=>edit(item.quantity+delta))
    }
    const note=add($('items'),'input','')
    note.placeholder='Cooking note · Enter to save'
    note.maxLength=120
    note.value=item.note||''
    note.setAttribute('aria-label','Note for '+item.name)
    note.onkeydown=e=>{if(e.key==='Enter')note.blur()}
    note.onchange=run(()=>edit(item.quantity,note.value))
  }
  $('bill').replaceChildren()
  const cost=(name,amount)=>{
    const row=add($('bill'),'div','')
    add(row,'span',name)
    add(row,'b','₹'+amount)
  }
  if(shared)for(const [id,value] of Object.entries(data.shares))cost('Member '+id,value)
  cost('Items',data.item_total)
  cost('Delivery',data.delivery_fee)
  cost('GST · 5%',data.gst)
  if(data.promo)cost(data.promo,-data.discount)
  $('total').textContent='₹'+data.total
  $('promo').hidden=!host||!data.items.length
  $('promo').querySelector('input').value=data.promo||''
  $('cartActions').replaceChildren()
  for(const issue of data.issues||[])add($('cartActions'),'small',issue,'warning')
  if(profileData.budget&&data.total>profileData.budget)add($('cartActions'),'small','Above budget','warning')
  if(data.total>2000)add($('cartActions'),'small','High-value order','warning')
  if(host&&data.items.length){
    add($('cartActions'),'button','Review cart','primary').onclick=()=>send('Preview my cart')
    if(data.promo)add($('cartActions'),'button','Remove promo').onclick=run(async()=>cart(await api('cart/promo',{code:''})))
  }
  if(!host)add($('cartActions'),'button','Leave group').onclick=run(async()=>{
    if(confirm('Leave this group and remove your dishes?'))cart(await api('cart/group',undefined,'DELETE'))
  })
  if(host&&(data.items.length||shared))add($('cartActions'),'button','Clear cart').onclick=run(async()=>{
    if(confirm('Clear all items and end any group?'))cart(await api('cart',undefined,'DELETE'))
  })
}
function line(text,cls){
  const node=add($('feed'),'p',text,cls)
  $('feed').scrollTop=$('feed').scrollHeight
  return node
}
function tracker(order){
  const node=$('tracker')
  node.hidden=false
  node.replaceChildren()
  add(node,'b',order.restaurant+' · '+order.status.replaceAll('_',' '))
  if(order.status==='CANCELLED')return
  const stages=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED']
  const steps=add(node,'div','')
  steps.id='steps'
  stages.forEach((stage,i)=>add(steps,'span',['Placed','Accepted','Cooking','On route','Delivered'][i],i<=stages.indexOf(order.status)?'done':''))
  if(stages.indexOf(order.status)<2)add(node,'button','Cancel order').onclick=run(async()=>{
    if(!confirm('Cancel this order?'))return
    const result=await api('orders/'+order.order_id+'/cancel',{})
    tracking?.close()
    tracker(result)
  })
}
function followOrder(id){
  tracking?.close()
  const stream=new EventSource('/api/orders/'+id+'/live')
  tracking=stream
  stream.onmessage=e=>{
    const order=JSON.parse(e.data)
    tracker(order)
    if(['CANCELLED','DELIVERED'].includes(order.status))stream.close()
  }
  stream.onerror=()=>{stream.close();$('errorBar').textContent='Tracking paused. Open Orders to reconnect.'}
}
function cards(parent,rows,compact=false){
  for(const venue of rows){
    const food=venue.matching_dishes.filter(d=>compact||!$('jain').checked||d.jain)
    if(!food.length)continue
    const card=add(parent,'details','','venue')
    const title=add(card,'summary',venue.name+'  ·  '+food.length+' dishes ')
    add(title,'span',venue.is_open?'Open · '+Math.min(...food.map(d=>d.eta_minutes))+' min':'Closed','chip')
    card.open=parent.children.length===1||compact&&venue===rows[0]
    const render=()=>{
      if(!card.open||card.children.length>1)return
      for(const dish of compact?food.slice(0,3):food){
        const row=add(card,'div','','food')
        add(row,'b',dish.name+' · ₹'+dish.price)
        const button=add(row,'button','+ Add','mini')
        button.disabled=!venue.is_open
        button.onclick=run(async()=>{
          let basket
          try{basket=await api('cart',{dish_id:dish.dish_id})}
          catch(err){
            if(err.code!=='MIXED_RESTAURANTS')throw err
            if(!confirm('Clear your current cart and end any group to switch restaurants?'))return
            cart(await api('cart',undefined,'DELETE'))
            basket=await api('cart',{dish_id:dish.dish_id})
          }
          cart(basket)
          if($('panel').open)$('menuMsg').textContent='Added '+dish.name+' · Total ₹'+basket.total
        })
        const meta=add(row,'div','')
        add(meta,'span',dish.jain?'Jain · Veg':dish.food_type,'chip')
        add(meta,'span','Spice '+dish.spice+'/5','chip')
        add(meta,'span',dish.eta_minutes+' min','chip')
        for(const risk of dish.allergens??['Allergens unknown'])add(meta,'span',risk,'chip risk')
        if(dish.description)add(row,'small',dish.description)
      }
      if(compact&&food.length>3)add(card,'button','Full menu','mini').onclick=run(async()=>{
        openPanel('browse','Explore')
        $('jain').checked=false
        $('venues').replaceChildren()
        cards($('venues'),[await api('restaurants/'+encodeURIComponent(venue.restaurant_id)+'/menu')])
      })
    }
    card.ontoggle=render
    render()
  }
}
function openPanel(id,title){
  for(const key of ['browse','editPrefs','past','sharing'])$(key).hidden=key!==id
  $('panelTitle').textContent=title
  $('panel').showModal()
}
$('closePanel').onclick=()=>$('panel').close()
let searchNumber=0
async function explore(){
  const n=++searchNumber
  const params=new URLSearchParams({query:$('find').value,sort_by:$('sort').value,include_closed:$('closed').checked,min_spice:$('hot').checked?4:0})
  if($('cheap').checked)params.set('max_price',149)
  const venues=await api('restaurants?'+params)
  if(n!==searchNumber)return
  $('venues').replaceChildren()
  cards($('venues'),venues)
  $('menuMsg').textContent=$('venues').children.length+' matching restaurants'
}
$('explore').onclick=run(async()=>{openPanel('browse','Explore');await explore()})
$('filters').onsubmit=run(explore)
$('filters').onchange=run(explore)
$('orders').onclick=run(async()=>{
  openPanel('past','Your orders')
  const orders=await api('orders')
  $('past').textContent=orders.length?'':'No orders yet'
  for(const o of orders){
    const box=add($('past'),'div','','venue')
    add(box,'b',o.restaurant+' · ₹'+o.total+' · '+o.status)
    add(box,'p',new Date(o.created_at).toLocaleString())
    for(const i of o.items)add(box,'p',i.quantity+' × '+i.name+(i.note?' · '+i.note:''))
    add(box,'button','Reorder').onclick=run(async()=>{cart(await api('orders/'+o.order_id+'/reorder',{}));$('panel').close()})
    if(!['CANCELLED','DELIVERED'].includes(o.status))add(box,'button','Track').onclick=()=>{followOrder(o.order_id);$('panel').close()}
  }
})
$('refreshCart').onclick=run(async()=>cart(await api('cart')))
$('groups').onclick=run(()=>openPanel('sharing','Group cart'))
async function group(code){
  cart(await api('cart/group',{code}))
  $('panel').close()
}
$('createGroup').onclick=run(()=>group())
$('joinGroup').onsubmit=run(e=>group(e.target.elements.code.value.trim()))
$('promo').onsubmit=run(async e=>cart(await api('cart/promo',{code:e.target.querySelector('input').value})))
const areas={
  Hyderabad:[['Banjara Hills',17.415,78.435],['Madhapur',17.448,78.391]],
  Bengaluru:[['Indiranagar',12.978,77.641],['Koramangala',12.935,77.625]],
  Chennai:[['Mylapore',13.033,80.269],['Adyar',13.006,80.257]],
  Pune:[['Kothrud',18.508,73.808],['Shivajinagar',18.53,73.847]],
  Mumbai:[['Bandra',19.055,72.84],['Dadar',19.018,72.844]],
  Delhi:[['Connaught Place',28.631,77.217],['Saket',28.524,77.207]]
}
const prefs=$('editPrefs').elements
for(const city in areas)prefs.city.add(new Option(city,city))
function populateAreas(){
  $('area').replaceChildren(new Option('City average or custom coordinates',''))
  areas[prefs.city.value].forEach(([label],n)=>$('area').add(new Option(label,n)))
}
$('area').onchange=()=>{
  const [label,lat,lon]=areas[prefs.city.value][$('area').value]||['','','']
  prefs.address_label.value=label
  prefs.lat.value=lat
  prefs.lon.value=lon
}
prefs.city.onchange=()=>{populateAreas();$('area').onchange()}
$('settings').onclick=run(()=>{
  openPanel('editPrefs','Preferences')
  for(const k of Object.keys(profileData))if(prefs[k])prefs[k].value=profileData[k]??''
  populateAreas()
})
$('editPrefs').onsubmit=run(async e=>{
  const data=Object.fromEntries(new FormData(e.target))
  for(const key of ['lat','lon','budget'])data[key]=data[key]===''?null:Number(data[key])
  data.allergens=data.allergens.split(',').map(s=>s.trim()).filter(Boolean)
  await api('profile',data,'PUT')
  location.reload()
})
function handle(event){
  if(event.type==='delta'){
    partial??=line('')
    partial.textContent+=event.text
    $('feed').scrollTop=$('feed').scrollHeight
    return
  }
  if(event.type!=='tool'){
    if(partial){partial.textContent=event.text;partial=null}
    else line(event.text)
    if(speak&&window.speechSynthesis){
      const speech=new SpeechSynthesisUtterance(event.text)
      speech.lang=$('locale').value
      speechSynthesis.speak(speech)
    }
    return
  }
  const {name,args,result}=event
  const detail=add($('feed'),'details','')
  add(detail,'summary','↳ '+name)
  add(detail,'pre',JSON.stringify({args,result},null,2))
  if(result.error)return
  if(name==='search_restaurants')cards($('feed'),result.restaurants,true)
  if(name==='get_menu')cards($('feed'),[result],true)
  if(name==='preview_order'){
    const items=result.items.map(i=>i.quantity+' × '+i.name+'  ₹'+i.price*i.quantity)
    const split=Object.entries(result.shares).filter(()=>!!result.share_code).map(([id,value])=>'Member '+id+' · ₹'+value)
    line([result.restaurant,...items,...split,'Items ₹'+result.item_total+' · Delivery ₹'+result.delivery_fee+' · GST ₹'+result.gst+' · Discount ₹'+result.discount,'Total  ₹'+result.total,...result.warnings].join('\n'),'receipt')
  }
  if(name==='cancel_order') {tracking?.close();tracker(result)}
  if(name==='place_order'){
    cart({items:[],total:0,shares:{},item_total:0,discount:0,delivery_fee:0,gst:0})
    followOrder(result.order_id)
  }else if(result.items&&!result.order_id)cart(result)
}
function send(text){
  if($('send').disabled)return
  speak=false
  $('text').value=text
  $('say').requestSubmit()
}
for(const button of $('suggest').children)button.onclick=()=>send(button.textContent)
$('say').onsubmit=async e=>{
  e.preventDefault()
  const message=$('text').value.trim()
  if(!message||$('send').disabled)return
  voiceStatus('')
  $('text').value=''
  $('send').disabled=true
  line(message,'me')
  try{
    const response=await api('chat',{message,locale:$('locale').value})
    let pending=''
    for await(const chunk of response.body.pipeThrough(new TextDecoderStream())){
      const parts=(pending+chunk).split('\n\n')
      pending=parts.pop()
      for(const part of parts)handle(JSON.parse(part.slice(6)))
    }
  }catch(err){line(err.message)}
  finally{partial=null;speak=false;$('send').disabled=false;$('text').focus()}
}
let speak=false
const mic=$('mic'), statusText=$('voiceStatus'), localMic=$('localMic')
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
const localSupported=window.isSecureContext&&navigator.mediaDevices?.getUserMedia&&window.MediaRecorder&&window.OfflineAudioContext&&window.Worker
const denied='Microphone blocked. Allow microphone access in site settings and device settings, then retry.'
const unavailable='No usable microphone. Connect one, close other recording apps and retry.'
const missed='No speech detected. Try again closer to the microphone.'
const problems={
  'not-allowed':denied,NotAllowedError:denied,SecurityError:denied,
  'audio-capture':unavailable,NotFoundError:unavailable,NotReadableError:unavailable,
  'no-speech':missed,network:'Browser speech service is offline.',
  'service-not-allowed':'Browser speech service is disabled.',
  'language-not-supported':'This browser cannot recognize the selected language.'
}
let active,worker,loaded=false
const useLocal=$('useLocal')
$('localChoice').hidden=!localSupported||!Speech
useLocal.checked=!Speech
useLocal.onchange=()=>{
  if(useLocal.checked)voiceStatus(loaded?'Ready to record.':'The first download requires a connection.',true)
  else voiceStatus('')
}
function voiceStatus(message,offer=false){
  statusText.textContent=message
  localMic.hidden=!offer||!localSupported
  if(offer&&!localSupported)statusText.textContent+=' Try keyboard dictation or type your message.'
}
function begin(label){
  window.speechSynthesis?.cancel()
  const session={draft:$('text').value,cleanup:()=>{}}
  active=session
  mic.textContent='Cancel'
  useLocal.disabled=$('locale').disabled=$('send').disabled=true
  voiceStatus(label)
  session.finish=(message,offer=false)=>{
    if(active!==session)return
    active=null
    clearTimeout(session.timer)
    mic.textContent='Speak'
    useLocal.disabled=$('locale').disabled=$('send').disabled=false
    voiceStatus(message,offer)
    session.cleanup()
  }
  session.timeout=ms=>{
    clearTimeout(session.timer)
    session.timer=setTimeout(()=>session.finish('Voice input timed out. Try again.',true),ms)
  }
  session.fail=code=>session.finish(problems[code]||'Speech recognition failed.',true)
  session.review=text=>{
    if(active!==session)return
    text=text?.trim()
    if(!text)return session.fail('no-speech')
    if($('text').value!==session.draft)return session.finish('Kept your typed message. Try speaking again.')
    const draft=[session.draft.trim(),text].filter(Boolean).join(' ')
    if(draft.length>$('text').maxLength)return session.finish('Message too long. Try a shorter phrase.')
    $('text').value=draft
    speak=true
    session.finish('Review the words, then press Send.')
    $('text').focus()
  }
  return session
}
function resetWorker(){
  worker?.terminate()
  worker=null
  loaded=false
  localMic.textContent='Load on-device voice (~45 MB)'
}
localMic.onclick=async()=>{
  if(active||$('send').disabled)return
  useLocal.checked=true
  if(!loaded){
    const s=begin('Downloading the voice model. Keep this tab open…')
    s.timeout(180000)
    s.cleanup=()=>{if(!loaded)resetWorker()}
    const failed=()=>s.finish('Voice model could not load. Check your connection and retry.',true)
    try{
      worker=new Worker('/voice-worker.js',{type:'module'})
      worker.onerror=failed
      worker.onmessage=({data})=>{
        if(!data.ready)return failed()
        loaded=true
        localMic.textContent='Record on device'
        s.finish('Ready. Tap Record on device to start.',true)
      }
      worker.postMessage({load:true})
    }catch{failed()}
    return
  }
  const s=begin('Waiting for microphone permission…')
  s.timeout(30000)
  let stream,recorder,stopTimer,processing=false
  function release(){stream?.getTracks().forEach(t=>t.stop())}
  s.cleanup=()=>{
    clearTimeout(stopTimer)
    release()
    if(processing)resetWorker()
  }
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    if(active!==s)return release()
    if(document.hidden)return s.finish('Recording stopped.',true)
    recorder=new MediaRecorder(stream)
    const chunks=[]
    recorder.ondataavailable=e=>chunks.push(e.data)
    recorder.onerror=()=>s.fail('audio-capture')
    recorder.onstop=async()=>{
      release()
      if(active!==s)return
      s.stop=null
      mic.textContent='Cancel'
      voiceStatus('Transcribing on this device…')
      s.timeout(90000)
      try{
        const bytes=await new Blob(chunks).arrayBuffer()
        const decoded=await new OfflineAudioContext(1,1,16000).decodeAudioData(bytes)
        if(active!==s)return
        const samples=decoded.getChannelData(0).slice(0,16000*12)
        if(samples.length<4000||!samples.some(x=>Math.abs(x)>.005))return s.fail('no-speech')
        processing=true
        worker.onerror=()=>s.fail()
        worker.onmessage=({data})=>{
          if(data.error)return s.fail()
          processing=false
          s.review(data.text)
        }
        worker.postMessage({samples,language:$('locale').value==='hi-IN'?'hindi':'english'},[samples.buffer])
      }catch{s.fail('no-speech')}
    }
    recorder.start()
    mic.textContent='Stop'
    voiceStatus('Recording on device for up to 12 seconds. Press Stop when done.')
    s.stop=()=>{if(recorder.state==='recording')recorder.stop()}
    stopTimer=setTimeout(s.stop,12000)
  }catch(err){s.fail(err.name)}
}
mic.onclick=()=>{
  if(active)return active.stop?active.stop():active.finish('Voice input cancelled.',true)
  if($('send').disabled)return
  if(!window.isSecureContext)return voiceStatus('Open the HTTPS website or localhost to use the microphone.')
  if(useLocal.checked&&localSupported){
    if(loaded)return localMic.onclick()
    return voiceStatus('Download the model once to record on this device.',true)
  }
  if(!Speech)return voiceStatus('Browser speech recognition is unavailable.',true)
  const s=begin('Allow microphone access if prompted. Your browser may process speech online.')
  s.timeout(25000)
  try{
    const ear=new Speech()
    ear.lang=$('locale').value
    ear.onstart=()=>{if(active===s)voiceStatus('Listening… Say your request.') }
    ear.onresult=e=>s.review(e.results[e.resultIndex||0]?.[0]?.transcript)
    ear.onerror=e=>s.fail(e.error)
    ear.onend=ear.onnomatch=()=>s.fail('no-speech')
    s.cleanup=()=>{try{ear.abort()}catch{}}
    ear.start()
  }catch(err){s.fail(err.name)}
}
function stopVoice(){
  active?.finish('Voice input cancelled.',true)
  resetWorker()
}
window.addEventListener('pagehide',stopVoice)
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&active?.stop)active.finish('Recording stopped.',true)
})
$('text').addEventListener('input',()=>{if(!active){speak=false;voiceStatus('')}})
if(!Speech)voiceStatus('Browser speech recognition is unavailable.',true)
new ResizeObserver(()=>{$('feed').scrollTop=$('feed').scrollHeight}).observe($('feed'))
start()
