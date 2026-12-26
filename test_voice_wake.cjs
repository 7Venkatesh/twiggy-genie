const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const els={},timers=new Map(),instances=[],sent=[],handlers={}
let next=0
const preferences={}
const spoken=[]
const synth={getVoices:()=>[{lang:'en-US'}],speak(u){spoken.push(u);u.onend?.()},cancel(){},resume(){}}
class Utterance{constructor(text){this.text=text}}
function element(id){return els[id]??=( {value:id==='voiceLanguage'?'en-IN':'',checked:false,hidden:false,dataset:{},selectedOptions:[{text:'English'}],setAttribute(){},addEventListener(){},focus(){}} )}
class Recognition{
 constructor(){instances.push(this)}
 start(){this.onstart?.()} abort(){this.aborted=true} stop(){this.stopped=true}
 say(text){const result=[{transcript:text}];result.isFinal=true;this.onresult({results:[result]})}
}
const drawer={open:true,addEventListener(n,cb){handlers[n]=cb}}
const document={hidden:false,addEventListener(n,cb){handlers[n]=cb}}
const window={SpeechRecognition:Recognition,speechSynthesis:synth,SpeechSynthesisUtterance:Utterance,isSecureContext:true,addEventListener(n,cb){handlers[n]=cb}}
function tick(){const e=[...timers].find(x=>x[1].delay===650);assert.ok(e,'restart scheduled');timers.delete(e[0]);e[1].fn()}
const c={window,document,drawer,SpeechSynthesisUtterance:Utterance,panel:{},$:element,busy:false,state:{},localStorage:{getItem(k){return preferences[k]??null},setItem(k,v){preferences[k]=v}},openPanel(){},el(){},setTimeout(fn,delay){timers.set(++next,{fn,delay});return next},clearTimeout(id){timers.delete(id)},api:async(url,data)=>{assert.equal(url,'/voice/translate');return {english:data.text,engine:'Groq'}},send:async(text,voice,language,original)=>{sent.push({text,voice,language,original});return {history:[{reply:'ok',action:'search'}],matches:[]}}}
vm.runInNewContext(fs.readFileSync('static/voice.js','utf8'),c)
const latest=()=>instances.at(-1)
async function run(){
 element('voiceLanguage').value='te-IN';element('readReply').checked=true; // An old preference must not affect the actual recognizer.
 assert.equal(window.startGenieWake(),true);assert.equal(element('handsFree').checked,true);assert.equal(latest().lang,'en-IN')
 latest().say('background conversation');assert.equal(sent.length,0);tick()
 latest().onend();assert.equal(element('handsFree').checked,true);tick()
 latest().say('Twiggy Genie');assert.equal(spoken.at(-1).lang,'en-IN');assert.match(spoken.at(-1).text,/listening/);tick();assert.equal(latest().lang,'en-IN');latest().say('spicy biryani')
 await new Promise(setImmediate)
 assert.equal(sent[0].text,'spicy biryani');assert.equal(sent[0].original,null);assert.equal(sent[0].language,'en-IN');assert.equal(element('voiceReview').hidden,true);tick()
 latest().say('Twiggy dosa');await new Promise(setImmediate);assert.equal(sent[1].text,'dosa');tick()
 latest().say('Genie vegetarian food');await new Promise(setImmediate);assert.equal(sent[2].text,'vegetarian food');assert.equal(sent.length,3)
 window.reviewGenieTranscript('spicy biryani under 300');await new Promise(setImmediate);assert.equal(sent.length,3);assert.equal(element('voiceReview').hidden,false);element('voiceConfirm').onclick();await new Promise(setImmediate);assert.equal(sent[3].language,'en-IN');
 handlers.close();assert.equal(element('handsFree').checked,false);assert.equal(element('voiceReview').hidden,true);
 assert.equal(window.startGenieWake(),true);element('handsFree').checked=false;element('handsFree').onchange();assert.equal(window.startGenieWake(),false);assert.equal(element('handsFree').checked,false)
 console.log('Wake phrase, silence restart, transcript gating, cancel and close tests passed.')
}
run().catch(e=>{console.error(e);process.exitCode=1})
