'use strict';
const $=id=>document.getElementById(id), panel=$('panel'), drawer=$('drawer')
const paths={bag:'M5 7h14l2 14H3L5 7ZM9 9V6a3 3 0 0 1 6 0v3',pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',heart:'M12 21 3 12C-3 4 7 0 12 7c5-7 15-3 9 5Z',filter:'M3 7h5m4 0h9M3 17h10m4 0h4M8 4h4v6H8zM13 14h4v6h-4z',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6'}
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>'
document.querySelectorAll('[data-i]').forEach(x=>x.innerHTML=icon(x.dataset.i))
let token=localStorage.twiggy5,state,rows=[],saved=new Set(JSON.parse(localStorage.picks||'[]')),onlySaved=false,category='',limit=12,timeout,tracking,busy=false
const defaults={city:'Bengaluru',diet:'any',budget:3000,minutes:90,spice:0,avoid:[],lat:null,lng:null,query:''}
function notify(text){
 const box=$('toast');(drawer.open?drawer:document.body).append(box);box.textContent=text;box.hidden=false;clearTimeout(timeout);timeout=setTimeout(()=>box.hidden=true,3900)
}
async function go(fn){try{await fn()}catch(e){notify(e.message)}}
async function api(url,data){
 const response=await fetch(url,{method:data===undefined?'GET':'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify(data)})
 if(response.status===401){localStorage.removeItem('twiggy5');throw Error('Session expired. Refresh to reconnect.')}
 if(response.status===429)throw Error('Too many messages. Try again in a minute.');if(!response.ok){const e=await response.json().catch(()=>({}));throw Error(typeof e.detail==='string'?e.detail:'Check your settings and try again.')}
 return response.json()
}
const tool=(name,data={})=>api('/api/'+name,data)
function el(parent,tag,text='',cls=''){const e=document.createElement(tag);e.textContent=text;e.className=cls;parent.append(e);return e}
function btn(parent,label,fn,cls=''){const e=el(parent,'button',label,cls);e.type='button';e.onclick=()=>go(async()=>{e.disabled=true;try{await fn()}finally{e.disabled=false}});return e}
function photo(parent,n,cls){
 const e=el(parent,'div','','photo '+cls);
 if(n>=16){n-=16;e.classList.add('extra');e.style.setProperty('--x',(n%6)*20+'%');e.style.setProperty('--y',Math.floor(n/6)*20+'%');return}
 e.style.setProperty('--x',(n%4)*100/3+'%');e.style.setProperty('--y',Math.floor(n/4)*100/3+'%')
}
function picture(name){
 const extra="Aloo Paratha|Bhel Puri|Chettinad Chicken|Chicken Kathi Roll|Chilli Paneer|Chole Bhature|Crab Masala|Dabeli|Dal Makhani|Egg Biryani|Egg Fried Rice|Fruit Custard|Grilled Chicken Bowl|Jeera Rice|Kadai Paneer|Kung Pao Chicken|Lemon Rice|Medu Vada|Mutton Biryani|Mysore Masala Dosa|Paneer Biryani|Paneer Tikka Salad|Peanut Chikki|Rasmalai|Rava Upma|Rogan Josh|Sprouts Chaat|Vada Pav|Veg Dum Biryani|Veg Manchurian".split('|').indexOf(name.split(' (')[0])
 if(extra>=0)return 16+extra
 const types=[/biryani/i,/paneer|rogan/i,/dosa/i,/noodles|manchurian/i,/salad|sprout|bowl/i,/puri|chaat/i,/jamun|rasmalai|custard|chikki/i,/fish/i,/thali|bhature|paratha/i,/prawn|crab/i,/idli|vada$|upma/i,/rice/i,/chicken/i,/brownie/i,/pav|dabeli/i,/dal|khichdi/i]
 const n=types.findIndex(t=>t.test(name));return n<0?8:n
}
function update(s){
 state=s;$('where').textContent=(s.filters.address||'Location')+', '+s.filters.city;$('count').textContent=s.blocked?.length||s.cart?.items.reduce((a,b)=>a+b.quantity,0)||0
 $('veg').classList.toggle('on',s.filters.diet!=='any')
}
let menu={}
async function load(){
 const data=await api('/browse');menu=data;rows=data.rows;update(data.state);$('sort').value=menu.sort;render()
}
async function apply(patch){
 if(busy)throw Error('Wait for Genie to finish.')
 await tool('search_dishes',{...state.filters,...patch,query:''});category='';$('q').value='';onlySaved=false;limit=12;await load();drawer.close()
}
function card(parent,m){
 const x=m.items[0],a=el(parent,'article');photo(a,picture(x.name),'cover')
 el(a,'span','★ '+Number(x.rating).toFixed(1),'rate')
 const fav=btn(a,'',()=>{if(saved.has(x.id))saved.delete(x.id);else saved.add(x.id);localStorage.picks=JSON.stringify([...saved]);fav.classList.toggle('on',saved.has(x.id));render()},'like'+(saved.has(x.id)?' on':''))
 fav.innerHTML=icon('heart');fav.setAttribute('aria-label','Save '+x.name)
 const b=el(a,'div','','body');el(b,'span',x.diet+' · '+m.eta+' min','tag'+(x.diet==='veg'?'':' meat'))
 el(b,'h3',x.name);btn(b,x.restaurant,()=>storeMenu(x.restaurant_id),'storeLink')
 const d=el(b,'details');el(d,'summary','Spice '+x.spice+'/5 · Allergens');el(d,'p',(x.allergens.join(', ')||'None listed')+' · '+x.id)
 const line=el(b,'div','','flex price');el(line,'span','₹'+m.total)
 btn(line,x.quantity===1?'Add +':'Add × '+x.quantity,async()=>{
 const r=await tool('add_to_cart',{dish_id:x.id,quantity:x.quantity});update(r);notify('Added to bag · ₹'+r.cart.total)
 },'add')
}
function render(){
 if(!state)return
 const f=state.filters,q=$('q').value.trim().toLowerCase(),cats=$('cats')
 cats.replaceChildren()
 for(const [label,n] of [['All',-1],['Dosa',2],['Biryani',0],['Paneer',1],['Chinese',3],['Street Food',5],['Desserts',6],['Healthy',4],['Seafood',7],['South Indian',10],['North Indian',8]]){
 const key=n===-1?'':label.toLowerCase()
 if(key&&!rows.some(r=>[r.items[0].name,r.cuisine].join(' ').toLowerCase().includes(key)))continue
 const b=btn(cats,'',()=>{category=key;limit=12;render()},category===key?'on':'')
 if(n>=0)photo(b,n,'mini');else el(b,'span','✦','allIcon');el(b,'span',label)
 }
 const filtered=rows.filter(m=>{
 const x=m.items[0];return (!onlySaved||saved.has(x.id))&&[x.name,m.cuisine].join(' ').toLowerCase().includes(category)&&[x.name,m.cuisine,x.restaurant,x.id].join(' ').toLowerCase().includes(q)
 })
 const sort=$('sort').value
 if(sort!==menu.sort){
 const metric=m=>({price:m.total,expensive:-m.total,eta:m.eta,rating:-m.items[0].rating,light:+!(/salad|sprouts|idli|khichdi|upma/i.test(m.items[0].name))})[sort]
 filtered.sort((a,b)=>metric(a)-metric(b)||b.items[0].rating-a.items[0].rating||a.total-b.total||a.eta-b.eta||a.items[0].id.localeCompare(b.items[0].id))
 }
 $('saved').classList.toggle('on',onlySaved)
 $('title').textContent=onlySaved?'Saved dishes':menu.alternative?'Alternative dishes':q||category||menu.active?'Your matches':'Popular near you'
 $('summary').textContent=[menu.active?menu.quantity+' × '+(f.query||'all dishes'):'',filtered.length+' dishes in '+f.city,f.diet==='any'?'':f.diet,'up to ₹'+f.budget,f.minutes+' min max',f.avoid.length?'excluding '+f.avoid.join(', '):'',f.min_rating?'★ '+f.min_rating+'+':'',f.spice?'spice '+f.spice+'+':'','delivery included'].filter(Boolean).join(' · ')
 const grid=$('grid');grid.replaceChildren()
 filtered.slice(0,limit).forEach(m=>card(grid,m))
 if(!filtered.length)el(grid,'p',onlySaved?'Tap the heart on a dish to save it. Saved dishes follow your city and filters.':'No matches. Change your search or review preferences.')
 $('more').hidden=filtered.length<=limit
}
function openPanel(title,chat=false){
 if(!chat)window.stopGenieVoice?.()
 drawer.classList.toggle('genie-wide',chat)
 $('voiceBar').hidden=!chat
 clearTimeout(window.detailTimer);$('toast').hidden=true
 $('label').textContent=title;panel.replaceChildren();$('send').hidden=!chat;if(!drawer.open)drawer.showModal();panel.scrollTop=0
}
function preferences(){
 openPanel('Your preferences')
 el(panel,'p','Changes start a fresh chat. Existing bag items are checked again.')
 const f=state.filters,form=el(panel,'form')
 function field(label,key,min,max,step=1){
 const l=el(form,'label',label),i=el(l,'input');Object.assign(i,{type:'number',name:key,min,max,step,value:f[key]??'',required:step===1})
 }
 const select=el(el(form,'label','Diet'),'select');for(const [v,l] of [['any','Any'],['veg','Vegetarian'],['jain','Jain']])select.add(new Option(l,v));select.value=f.diet
 field('Maximum total including delivery (₹)','budget',1,100000);field('Maximum ETA (minutes)','minutes',1,180);field('Minimum spice (0 for any)','spice',0,5);field('Minimum rating (0 for any)','min_rating',0,5,'any')
 el(form,'h3','Exclude allergens')
 const checks=el(form,'div','','flex')
 for(const a of ['peanut','dairy','egg','gluten','soy','tree_nut','shellfish']){
 const l=el(checks,'label'),i=el(l,'input');Object.assign(i,{type:'checkbox',value:a,checked:f.avoid.includes(a)});l.append(' '+a.replace('_',' '))
 }
 el(form,'p','Catalogue labels only. Cross-contact is unknown. Use the map to change your location.')
 el(form,'button','Apply preferences','hot')
 form.onsubmit=e=>{e.preventDefault();const args={diet:select.value,avoid:[...checks.querySelectorAll(':checked')].map(i=>i.value)}
 for(const [k,v] of new FormData(form))args[k]=v===''?null:Number(v)
 go(()=>apply(args))}
}
function showBag(quote=null){
 openPanel(quote?'Review order':'Your bag')
 if(state.blocked){el(panel,'p',state.warning);for(const id of state.blocked)btn(panel,'Remove '+id,()=>edit(id,0),'outline');return}
 const bill=quote?.bill||state.cart
 if(!bill.items.length){el(panel,'p','Your bag is empty. Add a dish to get started.');if(state.last_order)btn(panel,'Track last order',()=>orderDetails(state.last_order),'dark');return}
 el(panel,'h3',bill.items[0].restaurant+' · '+state.filters.city)
 for(const x of bill.items){
 el(panel,'b',x.name);const row=el(panel,'div','','flex')
 if(!quote)btn(row,'−',()=>edit(x.id,x.quantity-1))
 el(row,'span',x.quantity+' × ₹'+x.price)
 if(!quote)btn(row,'+',()=>edit(x.id,x.quantity+1))
 el(row,'strong','₹'+x.price*x.quantity,'fill')
 el(panel,'p','Listed allergens · '+(x.allergens.join(', ')||'None listed'))
 }
 el(panel,'p','Items ₹'+(bill.total-bill.delivery)+' + delivery ₹'+bill.delivery+' · '+bill.eta+' min')
 el(panel,'h3','Deliver to '+bill.destination.address)
 el(panel,'p',bill.destination.city+' · '+profile.name)
 deliveryMap(panel,bill.destination,bill.pickup)
 if(!quote)btn(panel,'Change address',()=>addressBook(true),'outline')
 el(panel,'h2','Total ₹'+bill.total)
 el(panel,'p','Simulated checkout. No money will be charged.')
 if(!quote)btn(panel,'Review order →',async()=>showBag(await tool('preview_order')),'hot')
 else{
 if(quote.ask_again)el(panel,'b','This order exceeds ₹2,000. Please confirm a second time.')
 btn(panel,(quote.ask_again?'Confirm again · ':'Confirm order · ')+'₹'+bill.total,async()=>{
 const o=await tool('confirm_order',{quote:quote.quote,approved:true});if(o.ask_again)return showBag(o)
 update(await tool('get_cart'));await track(o.order);await orderDetails(o.order)
 },'hot');btn(panel,'Back to bag',()=>showBag(),'outline')
 el(panel,'p','Optional: share this reviewed demo order as a WhatsApp draft. No real restaurant dispatch or payment. Choose the recipient yourself.')
 btn(panel,'Open WhatsApp order draft',()=>{window.open(whatsappDraftUrl(bill),'_blank','noopener,noreferrer')},'whatsapp-draft')
 }
}
async function edit(dish,quantity){update(await tool('set_quantity',{dish,quantity}));showBag()}
async function track(order){
 clearTimeout(tracking);const o=await tool('track_order',{order});$('last').hidden=false;$('last').onclick=()=>go(()=>orderDetails(order));$('last').textContent='Order #'+order.slice(-5)+' · '+o.status+' · ₹'+o.bill.total+' · Simulation'
 if(o.status!=='Delivered')tracking=setTimeout(()=>go(()=>track(order)),4000)
}
function conversation(data){
 openPanel('Genie chat',true)
 const f=state.filters, {latest,older}=latestAndOlder(data.history)
 let resultAnchor=null
 const bar=el(panel,'div','','flex genie-summary')
 el(bar,'p',f.city+' | '+f.diet+' | INR '+f.budget+' max | '+f.minutes+' min'+(f.min_rating?' | Rating '+f.min_rating+'+':'')+(f.spice?' | Spice '+f.spice+'+':'')+(f.avoid.length?' | Excluding '+f.avoid.join(', '):''))
 btn(bar,'New chat',()=>apply({}),'outline')
 function renderTurn(parent,t,featured=false){
  el(parent,'div',t.user,'bubble mine')
  if(t.english&&t.english!==t.user)el(parent,'small','English: '+t.english,'genie-english')
  el(parent,'div',featured?t.reply.replace(/Here are \d+ options/, 'Here are the featured options'):t.reply,'bubble')
  if(t.voice_reply)el(parent,'div',t.voice_reply,'bubble')
  el(parent,'small',t.engine==='LLM'?'Model assisted':'Local rules')
 }
 if(!latest)el(panel,'div','Tell me your meal, budget and diet. Try "make it two" or "cheapest first".','bubble')
 else {
  const section=el(panel,'section','','genie-current')
  el(section,'h3',data.matches.length?'Latest search':'Latest conversation')
  renderTurn(section,latest,latest.action==='search'&&data.matches.length)
 }
 if(data.matches.length){
 const sorts=el(panel,'div','','flex')
 for(const [label,key,command] of [['Cheapest','price','cheapest first'],['Fastest','eta','fastest delivery'],['Top rated','rating','highest rated'],['Highest total','expensive','highest price first']]){
 const b=btn(sorts,label,()=>send(command));b.setAttribute('aria-pressed',String(data.sort===key))
 }
 const options=fullGenieMatches(data,menu)
 const count=el(panel,'p','','genie-count');resultAnchor=count
 const grid=el(panel,'div','','genie-results')
 let visible=0
 const more=btn(panel,'View more',()=>appendPicks(),'outline genie-more')
 function appendPicks(){
   const next=Math.min(options.length,visible+8)
   options.slice(visible,next).forEach(m=>card(grid,m))
   visible=next
   count.textContent='Showing '+visible+' of '+options.length+' matching options | prices include delivery'
   more.hidden=visible>=options.length
   more.textContent='View more ('+(options.length-visible)+' remaining)'
 }
 appendPicks()
 btn(panel,'See all matches on menu',()=>{drawer.close();$('title').scrollIntoView({block:'start'})},'outline')
 }
 btn(panel,'View bag',()=>showBag(),'dark')
 if(older.length){
  const previous=el(panel,'section','','genie-history')
  el(previous,'h3','Earlier conversation')
  for(const t of older)renderTurn(previous,t)
 }
 panel.scrollTop=0
 if(resultAnchor)requestAnimationFrame(()=>{if(drawer.open&&panel.contains(resultAnchor))panel.scrollTop=Math.max(0,resultAnchor.getBoundingClientRect().top-panel.getBoundingClientRect().top-8)})
}
async function send(text,voice=false,language=$('voiceLanguage')?.value||'en-IN',original_text=null){
 if(!voice)window.stopGenieVoice?.()
 if(busy)return
 if(!text.trim()){conversation(await api('/chat'));return}
 busy=true
 try{
 openPanel('✦ Genie chat',true);el(panel,'div',text,'bubble mine');el(panel,'p','Checking menus and delivery times…')
 $('send').querySelector('button').disabled=true
 const data=await api('/chat',{text,voice,language,original_text});if(data.history.at(-1).action==='search'){category='';$('q').value='';onlySaved=false;limit=12}await load();if(drawer.open&&!$('send').hidden)conversation(data);return data
 }finally{busy=false;$('send').querySelector('button').disabled=false}
}
for(const id of ['send','ask'])$(id).onsubmit=e=>{e.preventDefault();const i=$(id).querySelector('input');if(!busy){go(()=>send(i.value));i.value=''}}
$('examples').onclick=e=>{if(e.target.tagName==='BUTTON')go(()=>send(e.target.textContent+' food'))}
$('talk').onclick=()=>go(async()=>{
 if(busy||!state)return
 openPanel('Genie chat',true)
 el(panel,'p','Opening your conversation. Wake listening starts automatically unless you turn it off.')
 window.startGenieWake?.()
 const data=await api('/chat')
 if(drawer.open&&!$('send').hidden)conversation(data)
})
$('prefs').onclick=preferences;$('bag').onclick=()=>showBag();$('close').onclick=()=>drawer.close()

$('veg').onclick=()=>go(()=>apply({diet:state.filters.diet==='any'?'veg':'any'}))
$('saved').onclick=()=>{onlySaved=!onlySaved;render();$('title').scrollIntoView({block:'center'})}
$('clear').onclick=()=>go(()=>apply({}))
$('more').onclick=()=>{limit+=12;render()};$('q').oninput=()=>{limit=12;render()}
$('sort').onchange=()=>go(async()=>{
 const key=$('sort').value
 limit=12;render()
 if(!menu.active||busy)return
 $('sort').disabled=true
 try{await api('/chat',{text:{price:'cheapest first',expensive:'highest price first',eta:'fastest delivery',rating:'highest rated',light:'light food'}[key]});await load()}
 finally{$('sort').disabled=false}
})
async function start(){
 if(token){
    try{await load()}catch(e){if(localStorage.twiggy5)throw e;token=null}
 }
 if(!token){
    token=(await api('/session',{})).token
    const place=profile.addresses[0]||randomPlace()
    await tool('search_dishes',{...defaults,...place})
    localStorage.twiggy5=token
    remember(place)
    await load()
 }
 document.body.classList.remove('starting')
 if(state.last_order)await track(state.last_order)
}
