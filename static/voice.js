'use strict'
;(()=>{
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition,synth=window.speechSynthesis
 const mic='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8"/></svg>'
 const button=$('listen'),words=$('words'),end=$('endVoice'),read=$('readReply'),auto=$('handsFree'),language=$('voiceLanguage')
 const review=$('voiceReview'),transcript=$('voiceTranscript')
 $('voiceStart').innerHTML=button.innerHTML=mic
 const languages=['en-IN','te-IN','hi-IN','kn-IN','ml-IN','ta-IN','mr-IN']
 try{const saved=localStorage.getItem('genieVoiceLanguage');if(languages.includes(saved))language.value=saved}catch{}
 let generation=0,listener=null,watchdog,restart,utterance,reviewKey=null
 const active=key=>generation===key&&drawer.open&&!$('send').hidden&&!document.hidden
 const wakePrompt='Listening for Twiggy Genie, Twiggy or Genie.'
 function status(text,mode='idle'){
  words.textContent=text;$('voiceBar').dataset.mode=mode;end.hidden=mode==='idle'
  button.setAttribute('aria-label',mode==='listening'?'Stop listening':'Start listening')
  button.disabled=mode==='working'
 }
 function stop(message='Tap the mic to speak'){
  generation++;review.hidden=true;transcript.value='';reviewKey=null
  clearTimeout(watchdog);clearTimeout(restart)
  const r=listener;listener=null;if(r)try{r.abort()}catch{}
  if(utterance){utterance=null;synth?.cancel()}
  auto.checked=false;status(message)
 }
 window.stopGenieVoice=stop
 function schedule(key,wake,message){
  if(!active(key)||!auto.checked)return
  clearTimeout(restart);status(message,'waiting')
  restart=setTimeout(()=>{if(active(key)&&auto.checked)listen(wake)},650)
 }
 function done(key,message){
  if(!active(key))return
  clearTimeout(watchdog);utterance=null
  if(auto.checked)schedule(key,true,message||'Ready for the wake phrase.')
  else status(message||'Tap the mic for a follow-up')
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
  const locale=last.language||'en-IN',voices=synth.getVoices()
  const matching=voices.find(v=>v.lang.toLowerCase().startsWith(locale.slice(0,2).toLowerCase()))
  if(locale!=='en-IN'&&!matching){done(key,'No '+language.selectedOptions[0].text+' speech voice on this device. Read the results.');return}
  status('Genie is speaking.','speaking')
  const u=new SpeechSynthesisUtterance(reply);utterance=u
  u.lang=locale;if(matching)u.voice=matching
  u.onend=()=>{if(utterance===u)done(key)}
  u.onerror=()=>{if(utterance===u)done(key,'Audio reply unavailable. Read the results.')}
  watchdog=setTimeout(()=>{if(active(key)&&utterance===u){utterance=null;synth.cancel();done(key,'Audio timed out. Read the results.')}},28000)
  synth.speak(u)
 }
 async function submit(key,text){
  if(!active(key))return
  if(!text||text.length>500){stop('Please try a shorter request.');return}
  if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
  status('Finding matches.','working')
  try{const data=await send(text,true,language.value);if(active(key))respond(key,data)}
  catch(e){if(active(key)){if(auto.checked)done(key,e.message);else stop(e.message)}}
 }
 function wakeMatch(text){
  const match=text.match(/^(?:hey[ ,]+|hi[ ,]+)?(?:twiggy(?:[ ,]+genie)?|(?:tricky|veggie)[ ,]+genie|genie|ట్విగ్గీ(?:[ ,]+జీనీ)?|జీనీ|ट्विगी(?:[ ,]+जीनी)?|जीनी|ಟ್ವಿಗ್ಗಿ(?:[ ,]+ಜೀನಿ)?|ಜೀನಿ|ട്വിഗ്ഗി(?:[ ,]+ജീനി)?|ജീനി|ட்விக்கி(?:[ ,]+ஜீனி)?|ஜீனி)(?=$|[ ,.!?:-])/i)
  return match?text.slice(match[0].length).replace(/^[ ,.!?:-]+/,'').trim():null
 }
 function rearm(key,r,wake,message){
  if(!active(key)||r!==listener)return
  listener=null;clearTimeout(watchdog);try{r.abort()}catch{}
  if(auto.checked)schedule(key,wake,message||wakePrompt)
  else stop(message||'No speech detected. Tap the mic to try again.')
 }
 function listen(wake=false){
  if(busy){status('Wait for the current search to finish.');return}
  const repeat=auto.checked;stop();auto.checked=repeat
  if(!window.isSecureContext){stop('Use localhost or HTTPS to enable the microphone.');return}
  if(!Recognition){stop('Voice recognition unavailable. Use Chrome, or click the text field and press Windows + H.');return}
  const key=generation,prompt=wake?wakePrompt:'Listening for your food request.'
  try{
   const r=listener=new Recognition()
   r.lang=language.value;r.interimResults=true;r.continuous=false;r.maxAlternatives=1
   status('Allow microphone access to speak.','listening')
   r.onstart=()=>{if(active(key)&&r===listener)status(prompt,'listening')}
   r.onresult=e=>{
    if(!active(key)||r!==listener)return
    const list=Array.from(e.results);let text=list.map(v=>v[0].transcript).join(' ').trim()
    status(wake?prompt:(text||prompt),'listening')
    if(!list.length||!list.every(v=>v.isFinal))return
    if(wake){
     const cmd=wakeMatch(text)
     if(cmd===null){rearm(key,r,true,prompt);return}
     if(!cmd){rearm(key,r,false,'Genie is listening. Say your food request.');return}
     text=cmd
    }
    clearTimeout(watchdog);listener=null;try{r.stop()}catch{}
    if(!text||text.length>500){if(auto.checked)schedule(key,true,'Please try a shorter request.');else stop('Please try a shorter request.');return}
    if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
    reviewKey=key;transcript.value=text;review.hidden=false
    status('Review or edit the transcript before searching.','review');transcript.focus()
   }
   r.onend=()=>{if(active(key)&&r===listener)rearm(key,r,true,auto.checked?'Ready for your wake phrase.':'No speech detected. Tap the mic to try again.')}
   r.onerror=e=>{
    if(!active(key)||r!==listener)return
    if(e.error==='no-speech'&&auto.checked){rearm(key,r,true,'Ready for your wake phrase.');return}
    const messages={'not-allowed':'Microphone blocked. Allow it in site settings and try again.','service-not-allowed':'Speech service blocked. Try Chrome or Windows + H.','audio-capture':'Microphone not found. Check your input device.','no-speech':'No speech detected. Try again.','network':'Speech service could not connect. Try Windows + H in the text field.','language-not-supported':'The selected language is unavailable in this browser. Try Windows + H.'}
    stop(messages[e.error]||'Voice input interrupted. Tap the mic to retry.')
   }
   watchdog=setTimeout(()=>{if(active(key)&&listener===r)rearm(key,r,true,auto.checked?'Ready for the wake phrase.':'Listening timed out. Tap the mic to retry.')},45000)
   r.start()
  }catch{stop('Could not start voice input. Check microphone permissions.')}
 }
 $('voiceStart').onclick=()=>{
  if(busy||!state)return
  openPanel('Genie voice',true)
  el(panel,'div','Choose a language. Enable Wake word to call Twiggy Genie, Twiggy or Genie.','bubble')
  el(panel,'p','Microphone stays active only while the panel is open and visible. Confirm the transcript to search.')
  listen()
 }
 $('voiceConfirm').onclick=()=>{if(reviewKey===null||!active(reviewKey))return;const key=reviewKey,text=transcript.value.trim();if(!text)return;review.hidden=true;reviewKey=null;submit(key,text)}
 $('voiceCancel').onclick=()=>{if(auto.checked){review.hidden=true;reviewKey=null;done(generation,'Speech discarded. Ready for your wake phrase.')}else stop('Speech discarded. Tap the mic to retry.')}
 button.onclick=()=>{if(listener||auto.checked)stop('Listening stopped');else listen()}
 end.onclick=()=>stop('Voice chat ended')
 auto.onchange=()=>{if(auto.checked)listen(true);else stop('Wake word off. Tap the mic to speak.')}
 language.onchange=()=>{const repeat=auto.checked;stop('Language changed. Tap the mic to speak.');try{localStorage.setItem('genieVoiceLanguage',language.value)}catch{};if(repeat){auto.checked=true;listen(true)}}
 read.onchange=()=>{if(!read.checked&&utterance){utterance=null;synth.cancel();done(generation)}}
 drawer.addEventListener('close',()=>stop())
 $('close').addEventListener('click',()=>stop())
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
 window.addEventListener('pagehide',()=>stop())
 if(!synth||!window.SpeechSynthesisUtterance){read.checked=false;read.disabled=true}
})()
