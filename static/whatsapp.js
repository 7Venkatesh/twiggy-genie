"use strict";
const box=document.getElementById("messages"), input=document.getElementById("message"), form=document.getElementById("chat");
let token=localStorage.getItem("twiggy_wa_demo"),busy=false;
function bubble(text,mine=false){const e=document.createElement("div");e.className="bubble"+(mine?" mine":"");e.textContent=text;box.append(e);box.scrollTop=box.scrollHeight;return e;}
async function session(){token=(await (await fetch("/session",{method:"POST"})).json()).token;localStorage.setItem("twiggy_wa_demo",token);}
async function send(text){
 if(busy||!text.trim())return;busy=true;form.querySelector("button").disabled=true;bubble(text,true);input.value="";
 try{if(!token)await session(); const call=()=>fetch("/whatsapp-demo/message",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+token},body:JSON.stringify({text})});
 let r=await call();if(r.status===401){await session();r=await call()}if(!r.ok)throw Error("Try again shortly.");const data=await r.json();const b=bubble(data.reply);const m=data.reply.match(/reply CONFIRM ([A-Za-z0-9_-]+)/i);if(m){const btn=document.createElement("button");btn.className="confirm";btn.textContent="Confirm this simulated bill";btn.onclick=()=>{btn.disabled=true;send("CONFIRM "+m[1]);};b.append(btn);box.scrollTop=box.scrollHeight}
 }catch(e){bubble(e.message)}finally{busy=false;form.querySelector("button").disabled=false;}
}
form.onsubmit=e=>{e.preventDefault();send(input.value)};document.querySelectorAll("[data-message]").forEach(b=>b.onclick=()=>send(b.dataset.message));bubble("Hi! I am the Twiggy WhatsApp chatbot demo. Type HELP, choose a city, or ask for food. All orders are simulated.");
