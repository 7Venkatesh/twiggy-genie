'use strict'
;(()=>{
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition,synth=window.speechSynthesis
 const mic='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8"/></svg>'
 const button=$('listen'),words=$('words'),end=$('endVoice'),read=$('readReply'),auto=$('handsFree'),language=$('voiceLanguage')
 const review=$('voiceReview'),transcript=$('voiceTranscript'),englishReview=$('englishReview'),english=$('voiceEnglish'),confirm=$('voiceConfirm');let reviewingEnglish=false,translationSequence=0
 $('voiceStart').innerHTML=button.innerHTML=mic
 const languages=['en-IN','te-IN','hi-IN','kn-IN','ml-IN','ta-IN','mr-IN']
 try{const saved=localStorage.getItem('genieVoiceLanguage');if(languages.includes(saved))language.value=saved}catch{}
 let generation=0,listener=null,watchdog,restart,utterance,reviewKey=null
 const active=key=>generation===key&&drawer.open&&!$('send').hidden&&!document.hidden
 const wakePrompt='Listening for Twiggy Genie, Twiggy or Genie.'
 const greetings={'en-IN':"I'm listening. What would you like to eat?",'te-IN':'చెప్పండి. మీకు ఏమి కావాలి?','hi-IN':'बताइए, आपको क्या खाना है?','kn-IN':'ಹೇಳಿ, ನಿಮಗೆ ಏನು ಬೇಕು?','ml-IN':'പറയൂ, എന്താണ് കഴിക്കേണ്ടത്?','ta-IN':'சொல்லுங்கள், என்ன உணவு வேண்டும்?','mr-IN':'सांगा, तुम्हाला काय खायचे आहे?'}
 function say(key,text,locale,fallback,finished){
  if(!active(key))return
  if(!read.checked||!synth||!window.SpeechSynthesisUtterance){finished();return}
  let voices=synth.getVoices(),voice=voices.find(v=>v.lang.toLowerCase().startsWith(locale.slice(0,2).toLowerCase()))
  if(locale!=='en-IN'&&!voice){locale='en-IN';text=fallback;voice=voices.find(v=>v.lang.toLowerCase().startsWith('en'))}
  const u=new SpeechSynthesisUtterance(text);utterance=u;u.lang=locale;if(voice)u.voice=voice
  const after=()=>{if(!active(key)||utterance!==u)return;clearTimeout(watchdog);utterance=null;finished()}
  u.onend=after;u.onerror=after
  watchdog=setTimeout(()=>{if(active(key)&&utterance===u){utterance=null;synth.cancel();finished()}},15000)
  try{synth.resume?.();synth.speak(u)}catch{after()}
 }
 function status(text,mode='idle'){
  words.textContent=text;$('voiceBar').dataset.mode=mode;end.hidden=mode==='idle'
  button.setAttribute('aria-label',mode==='listening'?'Stop listening':'Start listening')
  button.disabled=mode==='working'
 }
 function stop(message='Tap the mic to speak'){
  generation++;translationSequence++;window.cancelGenieRecording?.();review.hidden=true;englishReview.hidden=true;transcript.value='';english.value='';reviewKey=null;reviewingEnglish=false;confirm.disabled=false
  clearTimeout(watchdog);clearTimeout(restart)
  const r=listener;listener=null;if(r)try{r.abort()}catch{}
  if(utterance){utterance=null;synth?.cancel()}
  auto.checked=false;status(message)
 }
 window.stopGenieVoice=stop
 window.reviewGenieTranscript=text=>{
  if(!drawer.open||document.hidden||$('send').hidden||!text||text.length>500)return
  stop();showReview(generation,text)
 }
 function preferredWake(){
  try{return localStorage.getItem('genieWakePreference')!=='off'}catch{return true}
 }
 window.startGenieWake=()=>{
  if(!drawer.open||$('send').hidden||document.hidden||busy)return false
  if(!preferredWake()){status('Wake listening is off. Enable it or tap the mic.');return false}
  auto.checked=true;listen(true);return true
 }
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
  let english=last.reply
  if(last.action==='search'&&rows.length){
   const first=rows[0],x=first.items[0]
   english+=' First, '+x.name+' from '+x.restaurant+', '+first.total+' rupees, in about '+first.eta+' minutes.'
  }
  status('Genie is speaking.','speaking')
  say(key,last.voice_reply||english,last.language||'en-IN',english,()=>done(key))
 }
 async function submit(key,text,original=null){
  if(!active(key))return
  if(!text||text.length>500){stop('Please try a shorter request.');return}
  if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
  status('Finding matches.','working')
  try{const data=await send(text,true,language.value,original);if(active(key))respond(key,data)}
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
   r.lang=wake?'en-IN':language.value;r.interimResults=true;r.continuous=false;r.maxAlternatives=3
   status('Allow microphone access to speak.','listening')
   r.onstart=()=>{if(active(key)&&r===listener)status(prompt,'listening')}
   r.onresult=e=>{
    if(!active(key)||r!==listener)return
    const list=Array.from(e.results);let text=list.map(v=>v[0].transcript).join(' ').trim()
    status(wake?prompt:(text||prompt),'listening')
    if(!list.length||!list.every(v=>v.isFinal))return
    if(wake){
     let cmd=wakeMatch(text)
     if(cmd===null){
      for(const alt of Array.from(list[0]||[]).slice(1)){
       const matched=wakeMatch(alt.transcript||'');if(matched!==null){cmd=matched;break}
      }
     }
     if(cmd===null){rearm(key,r,true,'Heard speech; waiting for your wake phrase.');return}
     if(!cmd){
      listener=null;clearTimeout(watchdog);try{r.stop()}catch{}
      status("Genie heard you. What's your request?",'speaking')
      say(key,greetings[language.value],language.value,greetings['en-IN'],()=>schedule(key,false,'Genie is listening. Say your food request.'))
      return
     }
     text=cmd
    }
    clearTimeout(watchdog);listener=null;try{r.stop()}catch{}
    if(!text||text.length>500){if(auto.checked)schedule(key,true,'Please try a shorter request.');else stop('Please try a shorter request.');return}
    if(/^(stop|cancel|stop listening|end voice chat)[.!?]*$/i.test(text)){stop('Voice chat ended');return}
    showReview(key,text)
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
  el(panel,'p','Microphone stays active only while the panel is open and visible. Searches run automatically; checkout still requires confirmation.')
  if(!window.startGenieWake())listen()
 }
 $('testVoice').onclick=()=>{
  stop('Testing speech playback.')
  const key=generation,checked=read.checked;read.checked=true
  if(!synth||!window.SpeechSynthesisUtterance){read.checked=checked;status('Speech synthesis is unavailable on this device.');return}
  status('Testing speaker.','speaking')
  say(key,greetings[language.value],language.value,greetings['en-IN'],()=>{read.checked=checked;done(key,'Speech test finished. Tap wake word to use Genie.')})
 }
 function needsTranslation(text){return language.value!=='en-IN'||/[^\x00-\x7F]/.test(text.replace(/[₹’“”]/g,''))}
 function resetTranslation(){
  translationSequence++;reviewingEnglish=false;englishReview.hidden=true;english.value='';confirm.disabled=false
  confirm.textContent=needsTranslation(transcript.value)?'Translate to English (Groq)':'Confirm and search'
 }
 async function showReview(key,text){
  reviewKey=key;transcript.value=text;review.hidden=false;resetTranslation()
  if(!needsTranslation(text)){
   review.hidden=true;reviewKey=null;submit(key,text);return
  }
  // An awakened spoken food request is read-only: automatically translate and search.
  // Keep manual repair available if translation fails or the user edits/cancels.
  const seq=++translationSequence
  confirm.disabled=true;status('Translating your food request into English...','working')
  try{
   const data=await api('/voice/translate',{text,language:language.value})
   if(!active(key)||seq!==translationSequence||reviewKey!==key)return
   const translated=(data.english||'').trim()
   if(!translated||translated.length>500||/[\u0900-\u0d7f]/.test(translated))throw Error('Translation needs correction.')
   english.value=translated;reviewingEnglish=true;englishReview.hidden=false
   review.hidden=true;reviewKey=null;translationSequence++
   submit(key,translated,text)
  }catch(e){
   if(!active(key)||seq!==translationSequence||reviewKey!==key)return
   reviewingEnglish=true;englishReview.hidden=false;english.value=''
   confirm.textContent='Search edited English';confirm.disabled=false
   status(e.message+' Enter English text below to search.','review');english.focus()
  }
 }
 transcript.oninput=resetTranslation
 confirm.onclick=async()=>{
  if(reviewKey===null||!active(reviewKey)||confirm.disabled)return
  const key=reviewKey,original=transcript.value.trim();if(!original)return
  if(needsTranslation(original)&&!reviewingEnglish){
   const seq=++translationSequence;confirm.disabled=true;status('Translating the reviewed request into English.','working')
   try{
    const data=await api('/voice/translate',{text:original,language:language.value})
    if(!active(key)||seq!==translationSequence||reviewKey!==key)return
    english.value=data.english;status('Confirm the English interpretation before searching.','review')
   }catch(e){
    if(!active(key)||seq!==translationSequence||reviewKey!==key)return
    english.value='';status(e.message+' Enter English text below.','review')
   }finally{
    if(active(key)&&seq===translationSequence&&reviewKey===key){reviewingEnglish=true;englishReview.hidden=false;confirm.textContent='Confirm and search';confirm.disabled=false;english.focus()}
   }
   return
  }
  const text=(reviewingEnglish?english.value:original).trim()
  if(!text||text.length>500)return
  if(/[\u0900-\u0d7f]/.test(text)){status('Please enter the English interpretation to search.','review');return}
  review.hidden=true;reviewKey=null;translationSequence++;submit(key,text,reviewingEnglish?original:null)
 }
 $('voiceCancel').onclick=()=>{if(auto.checked){review.hidden=true;reviewKey=null;translationSequence++;confirm.disabled=false;done(generation,'Speech discarded. Ready for your wake phrase.')}else stop('Speech discarded. Tap the mic to retry.')}
 button.onclick=()=>{if(listener||auto.checked)stop('Listening stopped');else listen()}
 end.onclick=()=>stop('Voice chat ended')
 auto.onchange=()=>{try{localStorage.setItem('genieWakePreference',auto.checked?'on':'off')}catch{};if(auto.checked)listen(true);else stop('Wake word off. Tap the mic to speak.')}
 language.onchange=()=>{const repeat=auto.checked;stop('Language changed. Tap the mic to speak.');try{localStorage.setItem('genieVoiceLanguage',language.value)}catch{};if(repeat){auto.checked=true;listen(true)}}
 read.onchange=()=>{if(!read.checked&&utterance){utterance=null;synth.cancel();done(generation)}}
 drawer.addEventListener('close',()=>stop())
 $('close').addEventListener('click',()=>stop())
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
 window.addEventListener('pagehide',()=>stop())
 if(!synth||!window.SpeechSynthesisUtterance){read.checked=false;read.disabled=true}
})()
