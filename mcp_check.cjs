// Use Node 22+ and @modelcontextprotocol/sdk. Without a URL, transport requests
// are passed to the real FastAPI ASGI app over stdin, never a fixture.
const { Client } = require('@modelcontextprotocol/sdk/client/index.js')
const { StreamableHTTPClientTransport } = require('@modelcontextprotocol/sdk/client/streamableHttp.js')
const assert = require('node:assert/strict')
const { spawn } = require('node:child_process')
const { createInterface } = require('node:readline')
const target = process.argv[2]
const base = new URL(target || 'http://testserver')
if(target && base.protocol !== 'https:' && !['127.0.0.1','localhost'].includes(base.hostname)) throw Error('Use HTTPS')
let child
function asgi(){
 const script=String.raw`
import os,sys,json,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as tmp:
    os.environ["DB_PATH"]=str(Path(tmp)/"client.sqlite")
    import main
    with TestClient(main.app) as client:
        for line in sys.stdin:
            req=json.loads(line)
            r=client.request(req["method"],req["path"],content=req["body"],headers=req["headers"])
            print(json.dumps(dict(status=r.status_code,headers=dict(r.headers),body=r.text)),flush=True)
`
 child=spawn(process.env.PYTHON||'python',['-u','-c',script],{stdio:['pipe','pipe','inherit']})
 const callbacks=[]
 createInterface({input:child.stdout}).on('line',line=>{
  const r=JSON.parse(line)
  callbacks.shift()(new Response([202,204].includes(r.status)?null:r.body,r))
 })
 return async (url,init={})=>{
  const req=new Request(url,init)
  const data=JSON.stringify({method:req.method,path:new URL(req.url).pathname,
    headers:Object.fromEntries(req.headers),body:await req.text()})
  return new Promise(resolve=>{callbacks.push(resolve);child.stdin.write(data+'\n')})
 }
}
async function verify(){
 const transportFetch=target?fetch:asgi()
 const r=await transportFetch(new URL('/api/eval/token',base),{
  method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({diet:'veg',allergens:['peanut'],city:'Bengaluru',budget:500})
 })
 assert.equal(r.status,200)
 const {token}=await r.json()
 const client=new Client({name:'twiggy-evaluator',version:'1.0.0'})
 const transport=new StreamableHTTPClientTransport(new URL('/mcp',base),{
   fetch:transportFetch,requestInit:{headers:{Authorization:'Bearer '+token}}
 })
 try{
  await client.connect(transport)
  const {tools}=await client.listTools()
  const required=['search_restaurants','get_menu','add_to_cart','view_cart','preview_order','place_order','track_order','cancel_order']
  for(const name of required) assert(tools.some(t=>t.name===name&&t.inputSchema&&t.outputSchema),name)
  const run=async(name,args={},error=false)=>{
   const value=await client.callTool({name,arguments:args})
   assert.equal(Boolean(value.isError),error,name)
   console.log(name,error?'rejected as expected':'OK')
   return value.structuredContent
  }
  const result=await run('search_restaurants',{max_price:500,max_eta:90,veg:true})
  const item=result.matches[0].items[0]
  assert(!item.allergens.includes('peanut')&&item.diet==='veg')
  await run('get_menu',{restaurant_id:item.restaurant_id})
  await run('add_to_cart',{dish_id:item.id,quantity:1})
  assert.equal((await run('view_cart')).cart.items[0].id,item.id)
  await run('place_order',{confirmation_id:'invalid'},true)
  const {confirmation_id}=await run('preview_order')
  // The harness acts as a consenting simulated buyer for this one demo bill.
  const order=await run('place_order',{confirmation_id})
  await run('place_order',{confirmation_id},true)
  const order_id=order.order_id
  await run('track_order',{order_id})
  assert.equal((await run('cancel_order',{order_id})).status,'CANCELLED')
  console.log('Official SDK test passed:',target?'HTTP':'ASGI adapter')
 }finally{await client.close()}
}
verify().catch(e=>{console.error(e.message);process.exitCode=1}).finally(()=>child?.stdin.end())
