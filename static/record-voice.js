'use strict'
;(()=>{
 const record=$('recordVoice'),sendBtn=$('sendRecording'),discard=$('discardRecording'),stateText=$('recordStatus')
 let recorder=null,stream=null,blob=null,timeout=null,version=0,upload=null
 function clearTracks(){if(stream){stream.getTracks().forEach(t=>t.stop());stream=null}}
 function cancel(){
  version++;clearTimeout(timeout);if(upload){upload.abort();upload=null}
  if(recorder&&recorder.state!=='inactive'){try{recorder.stop()}catch{}}
  recorder=null;clearTracks();blob=null;sendBtn.hidden=discard.hidden=true;record.disabled=false;record.textContent='Record with Groq'
  stateText.textContent='Optional alternative to browser voice. Audio is uploaded only when you press Send recording.'
 }
 window.cancelGenieRecording=cancel
 record.onclick=async()=>{
  if(recorder&&recorder.state==='recording'){recorder.stop();return}
  window.stopGenieVoice?.();cancel();const v=version
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){stateText.textContent='Recording unavailable in this browser.';return}
  try{
   const input=await navigator.mediaDevices.getUserMedia({audio:true})
   if(version!==v||!drawer.open||document.hidden){input.getTracks().forEach(t=>t.stop());return}
   stream=input;const chunks=[]
   const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t))
   recorder=new MediaRecorder(stream,mime?{mimeType:mime,audioBitsPerSecond:48000}:undefined)
   const r=recorder
   r.ondataavailable=e=>{if(v===version&&e.data.size)chunks.push(e.data)}
   r.onstop=()=>{
    if(v!==version)return
    clearTimeout(timeout);clearTracks();recorder=null;record.textContent='Record with Groq'
    blob=new Blob(chunks,{type:(r.mimeType||'audio/webm').split(';')[0]})
    if(blob.size<200||blob.size>400000){stateText.textContent='Recording empty or too large. Please retry.';blob=null;return}
    sendBtn.hidden=discard.hidden=false;stateText.textContent='English recording ready. Send to Groq for transcription, or discard.'
   }
   r.onerror=()=>{cancel();stateText.textContent='Microphone recording failed.'}
   r.start();record.textContent='Stop recording';discard.hidden=false
   stateText.textContent='Recording your English request (maximum 15 seconds).'
   timeout=setTimeout(()=>{if(v===version&&r.state==='recording')r.stop()},15000)
  }catch{cancel();stateText.textContent='Microphone unavailable. Check browser permissions.'}
 }
 discard.onclick=cancel
 sendBtn.onclick=async()=>{
  if(!blob||upload)return
  const v=version,data=blob;upload=new AbortController();sendBtn.disabled=true;record.disabled=true
  stateText.textContent='Transcribing your recording with Groq...'
  try{
   const res=await fetch('/voice/transcribe',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':data.type,'X-Voice-Consent':'yes'},body:data,signal:upload.signal})
   const result=await res.json().catch(()=>({}))
   if(v!==version)return
   if(!res.ok)throw Error(typeof result.detail==='string'?result.detail:'Speech service unavailable.')
   cancel();window.reviewGenieTranscript?.(result.text)
  }catch(e){if(v===version){stateText.textContent=e.message;upload=null}}
  finally{sendBtn.disabled=false;record.disabled=false}
 }
 drawer.addEventListener('close',cancel);document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel()})
 window.addEventListener('pagehide',cancel)
})()
