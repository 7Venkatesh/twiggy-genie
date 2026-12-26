'use strict'
;(()=>{
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
 const synth=window.speechSynthesis
 const mic='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8"/></svg>'
 const button=$('listen'),words=$('words'),end=$('endVoice'),read=$('readReply'),auto=$('handsFree')
 $('voiceStart').innerHTML=button.innerHTML=mic
 let generation=0,listener=null,watchdog,restart,utterance,reviewKey=null
 const review=$('voiceReview'),transcript=$('voiceTranscript')
 const language=$('voiceLanguage'); const available=['en-IN','te-IN','hi-IN','kn-IN','ml-IN','ta-IN','mr-IN'];
 try{const saved=localStorage.getItem('genieVoiceLanguage');if(available.includes(saved))language.value=saved}catch{}
 language.onchange=()=>{stop('Language changed. Tap the mic to speak.');try{localStorage.setItem('genieVoiceLanguage',language.value)}catch{}}
 const active=key=>generation===key&&drawer.open&&!$('send').hidden&&!document.hidden
 function status(text,mode='idle'){
  words.textContent=text
  $('voiceBar').dataset.mode=mode
  end.hidden=mode==='idle'
  button.setAttribute('aria-label',mode==='listening'?'Stop listening':'Start listening')
  button.disabled=mode==='working'
 }
 function stop(message='Tap the mic to speak'){
  generation++
  review.hidden=true;transcript.value='';reviewKey=null
  clearTimeout(watchdog);clearTimeout(restart)
  const r=listener;listener=null
  if(r)try{r.abort()}catch{}
  if(utterance){utterance=null;synth?.cancel()}
  auto.checked=false
  status(message)
 }
 window.stopGenieVoice=stop
 function done(key,message){
  if(!active(key))return
  clearTimeout(watchdog)
  utterance=null
  if(auto.checked){
   status('Ready for your next request…','waiting')
   restart=setTimeout(()=>{if(active(key)&&auto.checked)listen()},550)
  }else status(message||'Tap the mic for a follow-up')
 }
 function respond(key,data){
  if(!active(key)||!data)return
  const last=data.history.at(-1),rows=data.matches
  let reply=last.voice_reply||last.reply
  if(!last.voice_reply&&last.action==='search'&&rows.length){
   const first=rows[0],x=first.items[0]
   reply+=' First, '+x.name+' from '+x.restaurant+', '+first.total+' rupees, in about '+first.eta+' minutes.'
  }
  if(!read.checked||!synth||!window.SpeechSynthesisUtterance){done(key);return}
  status('Genie is speaking…','speaking')
  utterance=new SpeechSynthesisUtterance(reply.replaceAll('₹','rupees '))
  const locale=last.language||'en-IN'; const voices=synth.getVoices();
  const matching=voices.find(v=>v.lang.toLowerCase().startsWith(locale.slice(0,2).toLowerCase()));
  if(locale!=='en-IN'&&!matching){stop('No '+language.selectedOptions[0].text+' speech voice on this device. Read the results or install the language voice.');return}
  utterance.lang=locale;if(matching)utterance.voice=matching
  utterance.onend=()=>done(key)
  utterance.onerror=()=>{if(active(key))stop('Audio reply unavailable. You can still read the results.')}
  watchdog=setTimeout(()=>{if(active(key))stop('Tap the mic for a follow-up')},28000)
  synth.speak(utterance)
 }
 async function submit(key,text){
  if(!active(key))return
  if(!text||text.length>500){stop('Please try a shorter request.');return}
  if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
  status('Finding matches…','working')
  try{
   const data=await send(text,true,language.value)
   if(active(key))respond(key,data)
  }catch(e){if(active(key))stop(e.message)}
 }
 function listen(){
  if(busy){status('Wait for the current search to finish.');return}
  const repeat=auto.checked
  stop();auto.checked=repeat
  if(!window.isSecureContext){stop('Use localhost or HTTPS to enable the microphone.');return}
  if(!Recognition){stop('Voice recognition unavailable. Use Chrome, or click the text field and press Windows + H.');return}
  const key=generation
  try{
   const r=listener=new Recognition()
   r.lang=language.value;r.interimResults=true;r.continuous=false;r.maxAlternatives=1
   status('Allow microphone access to speak…','listening')
   r.onstart=()=>{if(active(key)&&r===listener)status('Listening…','listening')}
   r.onresult=e=>{
    if(!active(key)||r!==listener)return
    const list=Array.from(e.results)
    const text=list.map(v=>v[0].transcript).join(' ').trim()
    status(text||'Listening…','listening')
    if(!list.length||!list.every(v=>v.isFinal))return
    clearTimeout(watchdog);listener=null
    try{r.stop()}catch{}
    if(!text||text.length>500){stop('Please try a shorter request.');return}
    if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
    reviewKey=key;transcript.value=text;review.hidden=false;status('Review or edit the transcript before searching.','review');transcript.focus()
   }
   r.onend=()=>{if(active(key)&&r===listener)stop('No speech detected. Tap the mic to try again.')}
   r.onerror=e=>{
    if(!active(key)||r!==listener)return
    const messages={'not-allowed':'Microphone blocked. Allow it in site settings and try again.','service-not-allowed':'Speech service blocked. Try Chrome or Windows + H.','audio-capture':'Microphone not found. Check your input device.','no-speech':'No speech detected. Try again.','network':'Speech service could not connect. Try Windows + H in the text field.','language-not-supported':'The selected language is unavailable in this browser. Try Windows + H.'}
    stop(messages[e.error]||'Voice input interrupted. Tap the mic to retry.')
   }
   watchdog=setTimeout(()=>{if(active(key)&&listener===r)stop('Listening timed out. Tap the mic to retry.')},20000)
   r.start()
  }catch{stop('Could not start voice input. Check microphone permissions.')}
 }
 $('voiceStart').onclick=()=>{
  if(busy||!state)return
  openPanel('✦ Genie voice',true)
  el(panel,'div','Choose your preferred language and ask for food, budget or delivery speed.','bubble')
  el(panel,'p','Voice searches and filters the menu. Tap Add to change your bag.')
  listen()
 }
 $('voiceConfirm').onclick=()=>{if(reviewKey===null||!active(reviewKey))return;const key=reviewKey,text=transcript.value.trim();if(!text)return;review.hidden=true;reviewKey=null;submit(key,text)}
 $('voiceCancel').onclick=()=>stop('Speech discarded. Tap the mic to retry.')
 button.onclick=()=>{if(listener)stop('Listening stopped');else listen()}
 end.onclick=()=>stop('Voice chat ended')
 auto.onchange=()=>{if(!auto.checked&&$('voiceBar').dataset.mode==='waiting')stop()}
 read.onchange=()=>{if(!read.checked&&utterance)stop('Spoken replies off')}
 drawer.addEventListener('close',()=>stop())
 $('close').addEventListener('click',()=>stop())
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
 window.addEventListener('pagehide',()=>stop())
 if(!synth||!window.SpeechSynthesisUtterance){read.checked=false;read.disabled=true}
})()
