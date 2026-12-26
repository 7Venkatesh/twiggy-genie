'use strict'
// Local demo pins are independent of device geolocation.
const places={
 Bengaluru:[['Indiranagar',12.9784,77.6408],['Koramangala',12.9352,77.6245],['Jayanagar',12.9308,77.5838],['Malleshwaram',13.0031,77.5643]],
 Mumbai:[['Bandra West',19.0606,72.8363],['Powai',19.1176,72.906],['Andheri East',19.1155,72.8727],['Kurla',19.0726,72.8845]],
 Delhi:[['Connaught Place',28.6315,77.2167],['Karol Bagh',28.6519,77.1909],['Lajpat Nagar',28.5677,77.2433],['Hauz Khas',28.5494,77.2001]],
 Hyderabad:[['Banjara Hills',17.4156,78.4347],['Himayatnagar',17.4013,78.4852],['Begumpet',17.4447,78.4664],['Abids',17.3892,78.4765]],
 Chennai:[['T Nagar',13.0418,80.2341],['Mylapore',13.0335,80.2699],['Egmore',13.0732,80.2609],['Anna Nagar',13.085,80.21]],
 Pune:[['Koregaon Park',18.5362,73.894],['Shivajinagar',18.5308,73.8475],['Kothrud',18.5074,73.8077],['Camp',18.5132,73.88]]
}
const cities=Object.keys(places)
const profile=JSON.parse(localStorage.twiggyProfile5||'null')||{name:'Guest',email:'',phone:'',addresses:[]}
function persist(){
 localStorage.twiggyProfile5=JSON.stringify(profile)
 $('nickname').textContent=profile.name.split(' ')[0].slice(0,14)
 $('avatar').textContent=profile.name.split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase()
}
function remember(p){
 profile.addresses=[p,...profile.addresses.filter(x=>!(x.city===p.city&&x.lat===p.lat&&x.lng===p.lng))].slice(0,10)
 persist()
}
function randomPlace(city,avoid={}){
 const pick=a=>a[Math.floor(Math.random()*a.length)]
 city=city||pick(cities)
 const [area,lat,lng]=pick(places[city].filter(x=>x[1]!==avoid.lat||x[2]!==avoid.lng))
 return {city,lat,lng,address:'Flat '+(101+Math.floor(Math.random()*500))+', '+area}
}
function coords(f){return {city:f.city,address:f.address,lat:f.lat,lng:f.lng}}
function nearCity(p){
 return places[p.city].some(([,lat,lng])=>Math.hypot(lat-p.lat,(lng-p.lng)*Math.cos(lat*Math.PI/180))<0.095)
}
let offlineUntil=0
function deliveryMap(parent,dest,store=null,change=null){
 let offline=Date.now()<offlineUntil
 let location={...dest},zoom=store?14:offline?12:15,centre=store?{lat:(store.lat+location.lat)/2,lng:(store.lng+location.lng)/2}:location
 const box=el(parent,'div','','mapBox')
 const canvas=el(box,'div','','mapCanvas')
 const readout=el(box,'div','','mapReadout')
 const controls=el(box,'div','','mapControls')
 const caption=el(box,'small',change?'Tap the map to move the pin.':'Straight-line estimate · simulated delivery')
 const credit=el(box,'a','© OpenStreetMap contributors','credit')
 Object.assign(credit,{href:'https://www.openstreetmap.org/copyright',target:'_blank',rel:'noopener'})
 function project(p){
  const scale=256*2**zoom
  return [(p.lng+180)/360*scale,(1-Math.asinh(Math.tan(p.lat*Math.PI/180))/Math.PI)/2*scale]
 }
 const screen=p=>{const [x,y]=project(p),[cx,cy]=project(centre);return [x-cx+canvas.clientWidth/2,y-cy+canvas.clientHeight/2]}
 let rider=null,progress=0
 function move(t){
  progress=t
  if(!rider||!store)return
  const a=screen(store),b=screen(location)
  rider.style.left=a[0]+(b[0]-a[0])*t+'px'
  rider.style.top=a[1]+(b[1]-a[1])*t+'px'
  rider.hidden=t<=0||t>=1
 }
 function draw(){
  if(!box.isConnected)return
  const width=canvas.clientWidth,height=canvas.clientHeight
  const [cx,cy]=project(centre),left=cx-width/2,top=cy-height/2
  canvas.replaceChildren()
  readout.textContent=location.lat.toFixed(5)+', '+location.lng.toFixed(5)
  box.classList.toggle('offline',offline)
  if(offline){
   const spots=menu.locations.filter(x=>x.city===location.city)
   for(const point of spots){
    const [x,y]=screen(point)
    const dot=el(canvas,'span','','dot')
    dot.style.left=x+'px';dot.style.top=y+'px';dot.title=point.name
   }
   const labels=[]
   for(const [area,lat,lng] of places[location.city]){
    const [x,y]=screen({lat,lng})
    if(x<0||y<0||x>width||y>height-20||labels.some(([a,b])=>Math.abs(a-x)<80&&Math.abs(b-y)<18))continue
    const label=el(canvas,'span',area,'area')
    label.style.left=Math.max(52,Math.min(width-52,x))+'px'
    label.style.top=(y+8)+'px'
    labels.push([x,y])
   }
  }else
  for(let x=Math.floor(left/256);x*256<left+width;x++)for(let y=Math.floor(top/256);y*256<top+height;y++){
   const tile=el(canvas,'img')
   tile.alt='';tile.draggable=false
   tile.style.left=(x*256-left)+'px';tile.style.top=(y*256-top)+'px'
   tile.onerror=()=>{
    if(!tile.isConnected||offline)return
    offline=true;offlineUntil=Date.now()+45000
    if(!store)zoom=12
    draw()
   }
   tile.src='https://tile.openstreetmap.org/'+zoom+'/'+x+'/'+y+'.png'
  }
  function marker(p,label,cls){
   const [x,y]=screen(p),m=el(canvas,'span',label,'marker '+cls)
   m.style.left=x+'px';m.style.top=y+'px';return m
  }
  if(store){
   const [x,y]=screen(store),[u,v]=screen(location)
   const line=el(canvas,'div','','leg')
   Object.assign(line.style,{width:Math.hypot(u-x,v-y)+'px',left:x+'px',top:y+'px',transform:'rotate('+Math.atan2(v-y,u-x)+'rad)'})
   marker(store,'Pickup','pickup')
  }
  marker(location,'You','drop')
  if(store){rider=marker(store,'●','rider');move(progress)}
 }
 function fit(){
  if(store){
   zoom=15
   while(zoom>8){
    const [x,y]=screen(store)
    if(x>43&&x<canvas.clientWidth-43&&y>48&&y<canvas.clientHeight-48)break
    zoom--
   }
  }
  draw()
 }
 if(change){
  canvas.classList.add('selectable')
  canvas.onclick=e=>{
   const rect=canvas.getBoundingClientRect(),[x,y]=project(centre),scale=256*2**zoom
   const lng=(x+e.clientX-rect.left-rect.width/2)/scale*360-180
   const lat=Math.atan(Math.sinh(Math.PI*(1-2*(y+e.clientY-rect.top-rect.height/2)/scale)))*180/Math.PI
   const next={city:location.city,address:'Dropped pin',lat:+lat.toFixed(6),lng:+lng.toFixed(6)}
   if(!nearCity(next)){notify('Choose a pin closer to the delivery area.');return}
   centre=location=next;change(next);draw()
  }
  for(const [label,delta] of [['+',1],['−',-1]])btn(controls,label,()=>{zoom=Math.min(18,Math.max(11,zoom+delta));draw()}).setAttribute('aria-label',delta>0?'Zoom in':'Zoom out')
 }
 el(box,'span','Offline · green dots are open restaurants','fallback')
 fit()
 const observer=new ResizeObserver(()=>{if(!box.isConnected)observer.disconnect();else if(box.dataset.w!==String(canvas.clientWidth)){box.dataset.w=canvas.clientWidth;fit()}})
 box.dataset.w=canvas.clientWidth;observer.observe(canvas)
 return move
}
function addressBook(back=false){
 openPanel('Delivery location')
 let draft=coords(state.filters)
 if(draft.lat===null)draft=randomPlace(draft.city)
 const select=el(panel,'select');select.id='city';select.setAttribute('aria-label','Delivery city')
 cities.forEach(c=>select.add(new Option(c,c)));select.value=draft.city
 const map=el(panel,'div')
 const address=el(el(panel,'label','House, street or address label'),'input')
 Object.assign(address,{id:'address',maxLength:120,value:draft.address||'',placeholder:'Enter a label for this pin'})
 el(panel,'p','The pin sets the ETA. Editing the label does not move it. All suggested addresses are fictional.')
 function redraw(p){
  draft=p;select.value=p.city;address.value=p.address;map.replaceChildren()
  deliveryMap(map,p,null,next=>{draft=next;address.value='Dropped pin'})
 }
 redraw(draft)
 select.onchange=()=>redraw(randomPlace(select.value))
 const actions=el(panel,'div','','flex')
 btn(actions,'Shuffle address',()=>redraw(randomPlace(select.value,draft))).id='shuffle'
 btn(actions,'Random city',()=>redraw(randomPlace(cities.filter(c=>c!==draft.city)[Math.floor(Math.random()*(cities.length-1))]))).id='randomCity'
 const save=btn(panel,'Deliver here',async()=>{
  const p={...draft,address:address.value.trim()||'Dropped pin'}
  await apply(p,true);remember(p)
  if(back)showBag()
  notify(state.blocked?'Bag needs review for the new address.':'Delivery location updated')
 },'hot');save.id='savePlace'
 el(panel,'h3','Saved locations')
 profile.addresses.forEach((p,i)=>{
  const row=el(panel,'div','','addressRow')
  btn(row,p.address+' · '+p.city,()=>redraw(p),'addressBtn')
  if(i>0)btn(row,'Remove',()=>{profile.addresses=profile.addresses.filter(x=>x!==p);persist();row.remove()})
 })
}
function account(){
 openPanel('My profile')
 const user=el(panel,'div','','userCard')
 el(user,'span',$('avatar').textContent,'largeAvatar')
 const info=el(user,'div');el(info,'h2',profile.name);el(info,'p',state.filters.city+' · '+saved.size+' saved dishes')
 if(identity.kind==='account')btn(panel,'Sign out',async()=>{await api('/api/logout',{});await setIdentity(null)},'outline')
 else btn(panel,'Sign in or create account',()=>loginForm(false),'hot')
 btn(panel,'My orders',orderList,'outline').id='orders'
 btn(panel,'Delivery addresses',()=>addressBook(),'outline')
 btn(panel,'Diet & preferences',preferences,'outline')
 const form=el(panel,'form');form.id='profileForm'
 for(const [key,title,type,max] of [['name','Display name','text',45],['email','Email (optional)','email',100],['phone','Mobile (optional)','tel',16]]){
  const input=el(el(form,'label',title),'input')
  Object.assign(input,{type,maxLength:max,name:key,value:profile[key],required:key==='name',autocomplete:'off'})
  if(key==='phone')input.pattern='[+]?[0-9 ]{7,15}'
 }
 el(form,'p','Display details are saved in this browser. Use fictional details only.')
 el(form,'button','Save profile','hot')
 form.onsubmit=e=>{
  e.preventDefault()
  const values=Object.fromEntries(new FormData(form));values.name=values.name.trim()
  if(!values.name)return notify('Enter your name.')
  Object.assign(profile,values);persist();account();notify('Profile saved')
 }
}
async function orderList(){
 openPanel('My orders')
 const view=el(panel,'div')
 const orders=await api('/orders')
 if(!orders.length)el(view,'p','No orders yet. Your next order will appear here.')
 for(const o of orders){
  const a=el(view,'section','','receipt')
  el(a,'h3',o.bill.items[0].restaurant)
  el(a,'p',new Date(o.created*1000).toLocaleString('en-IN')+' · '+o.status)
  el(a,'p',o.bill.items.map(x=>x.quantity+' × '+x.name).join(', '))
  btn(a,'₹'+o.bill.total+' · View order →',()=>orderDetails(o.order),'outline')
 }
}
async function orderDetails(order){
 openPanel('Track order')
 const view=el(panel,'div')
 const o=await tool('track_order',{order_id:order})
 if(!view.isConnected)return
 const b=o.bill
 const status=el(view,'h2',o.status)
 const bar=el(view,'div','','timeline')
 const labels=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED']
 labels.forEach(x=>el(bar,'span',humanStatus(x)))
 const move=b.destination?deliveryMap(view,b.destination,b.pickup):()=>{}
 el(view,'p','Order #'+order.slice(-5)+' · 30-second delivery simulation')
 el(view,'h3',b.items[0].restaurant)
 for(const x of b.items)el(view,'p',x.quantity+' × '+x.name+' · ₹'+x.quantity*x.price)
 el(view,'strong','Total ₹'+b.total+' including ₹20 delivery')
 if(b.destination)el(view,'p','Deliver to '+b.destination.address+', '+b.destination.city)
 btn(view,'My orders',orderList,'outline')
 const cancel=btn(view,'Cancel order',async()=>{
  await tool('cancel_order',{order_id:order});await track(order);await orderDetails(order)
 },'outline')
 function tick(data){
  if(!drawer.open||!view.isConnected)return
  status.textContent=humanStatus(data.status);cancel.hidden=!['PLACED','ACCEPTED'].includes(data.status)
  ;[...bar.children].forEach((s,i)=>s.classList.toggle('done',i<=labels.indexOf(data.status)))
  move(data.progress)
  if(!finishStates.includes(data.status))window.detailTimer=setTimeout(()=>go(async()=>tick(await tool('track_order',{order_id:order}))),1500)
 }
 tick(o)
}
function restaurants(){
 openPanel('Restaurants near you')
 el(panel,'p','Open restaurants with dishes matching your current search and preferences.')
 const groups=new Map()
 for(const m of rows){
  const x=m.items[0]
  if(!groups.has(x.restaurant_id))groups.set(x.restaurant_id,[])
  groups.get(x.restaurant_id).push(m)
 }
 if(!groups.size)el(panel,'p','No matches. Reset search or change your filters.')
 for(const [id,list] of groups){
  const m=list[0],x=m.items[0],b=btn(panel,'',()=>storeMenu(id),'restaurant')
  photo(b,picture(x.name),'thumb')
  const info=el(b,'div')
  el(info,'strong',x.restaurant);el(info,'p',m.cuisine+' · '+list.length+' picks')
  el(info,'p','From ₹'+Math.min(...list.map(v=>v.total))+' · '+Math.min(...list.map(v=>v.eta))+' min')
 }
}
function storeMenu(id){
 const list=rows.filter(m=>m.items[0].restaurant_id===id)
 if(!list.length)return notify('No dishes match the active preferences.')
 openPanel(list[0].items[0].restaurant)
 btn(panel,'← All restaurants',restaurants,'outline')
 el(panel,'p',list[0].cuisine+' · Open · '+list.length+' matching dishes')
 list.forEach(m=>card(panel,m))
}
$('account').onclick=account
$('place').onclick=$('locate').onclick=()=>addressBook()
$('restaurants').onclick=restaurants
persist()
go(start)
