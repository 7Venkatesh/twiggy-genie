const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const els={},timers=new Map(),instances=[],sent=[],handlers={}
let next=0
function element(id){return els[id]??=( {value:id==='voiceLanguage'?'en-IN':'',checked:false,hidden:false,dataset:{},selectedOptions:[{text:'English'}],setAttribute(){},addEventListener(){},focus(){}} )}
class Recognition{
 constructor(){instances.push(this)}
 start(){this.onstart?.()} abort(){this.aborted=true} stop(){this.stopped=true}
 say(text){const result=[{transcript:text}];result.isFinal=true;this.onresult({results:[result]})}
}
const drawer={open:true,addEventListener(n,cb){handlers[n]=cb}}
const document={hidden:false,addEventListener(n,cb){handlers[n]=cb}}
const window={SpeechRecognition:Recognition,isSecureContext:true,addEventListener(n,cb){handlers[n]=cb}}
function tick(){const e=[...timers].find(x=>x[1].delay===650);assert.ok(e,'restart scheduled');timers.delete(e[0]);e[1].fn()}
const c={window,document,drawer,panel:{},$:element,busy:false,state:{},localStorage:{getItem(){return null},setItem(){}},openPanel(){},el(){},setTimeout(fn,delay){timers.set(++next,{fn,delay});return next},clearTimeout(id){timers.delete(id)},send:async(text,voice,language)=>{sent.push({text,voice,language});return {history:[{reply:'ok',action:'search'}],matches:[]}}}
vm.runInNewContext(fs.readFileSync('static/voice.js','utf8'),c)
const latest=()=>instances.at(-1)
async function run(){
 element('handsFree').checked=true;element('handsFree').onchange()
 latest().say('background conversation');assert.equal(sent.length,0);tick()
 latest().onend();assert.equal(element('handsFree').checked,true);tick()
 latest().say('Twiggy Genie');tick();latest().say('spicy biryani')
 assert.equal(element('voiceTranscript').value,'spicy biryani');assert.equal(sent.length,0)
 element('voiceConfirm').onclick();await new Promise(setImmediate)
 assert.equal(sent[0].text,'spicy biryani');tick()
 latest().say('Twiggy dosa');assert.equal(element('voiceTranscript').value,'dosa')
 element('voiceCancel').onclick();tick()
 latest().say('Genie vegetarian food');assert.equal(element('voiceTranscript').value,'vegetarian food')
 assert.equal(sent.length,1)
 handlers.close();assert.equal(element('handsFree').checked,false);assert.equal(element('voiceReview').hidden,true)
 console.log('Wake phrase, silence restart, transcript gating, cancel and close tests passed.')
}
run().catch(e=>{console.error(e);process.exitCode=1})
