"""WhatsApp channel of Twiggy Genie; all commerce remains simulated."""
import hashlib,hmac,json,os,re
from contextlib import closing
import httpx
from fastapi import Depends,HTTPException,Request
from fastapi.responses import FileResponse,PlainTextResponse
from starlette.concurrency import run_in_threadpool

HELP=("Twiggy Genie demo (no real orders or payment). Try 'city Hyderabad', "
      "'vegetarian food under 300 no peanuts', 'add 1', 'bag', 'checkout', "
      "'CONFIRM <quote shown>' and 'track'. Never send real addresses or payment info.")

def bill_text(bill):
    if not bill["items"]: return "Your demo bag is empty."
    lines=[f"{x['quantity']} x {x['name']} — INR {x['price']*x['quantity']}" for x in bill["items"]]
    return "\n".join(lines+[f"Delivery INR {bill['delivery']} | Total INR {bill['total']} | ETA {bill['eta']} min"])

def reply(c,user,text):
    text=text.strip()
    if not text or len(text)>500:return "Enter a message of 1–500 characters."
    low=text.casefold()
    with c.locks[hash(user)%len(c.locks)]:
      try:
        if low in ("hi","hello","help","menu","start"):return HELP
        if low.startswith("city "):
            city=next((i for i in c.CENTRES if i.casefold()==low[5:].strip()),None)
            if not city:return "Choose "+", ".join(c.CENTRES)
            f=c.execute(user,"get_cart",{})["filters"].copy()
            f.update(city=city,lat=None,lng=None,address="",query="")
            r=c.execute(user,"search_dishes",f)
            return f"Demo city set to {city}. "+r.get("warning","What would you like to eat?")
        if low in ("bag","cart"):
            return bill_text(c.execute(user,"get_cart",{})["cart"])
        if low in ("checkout","review order","preview"):
            p=c.execute(user,"preview_order",{})
            return bill_text(p["bill"])+"\nSIMULATED ORDER ONLY. No money charged. To approve this exact bill within 120 seconds, reply CONFIRM "+p["quote"]
        m=re.fullmatch(r"confirm\s+([A-Za-z0-9_-]{8,100})",text,flags=re.I)
        if m:
            o=c.execute(user,"confirm_order",{"quote":m[1],"approved":True})
            if o.get("ask_again"):
                return "This order exceeds INR 2,000. Review again:\n"+bill_text(o["bill"])+"\nReply CONFIRM "+o["quote"]
            return f"Demo order {o['order']} accepted. No payment or real delivery. Reply TRACK."
        if low.startswith("confirm"):
            return "Please use CHECKOUT first, then reply with the exact CONFIRM code."
        if low in ("track","status","order status"):
            oid=c.execute(user,"get_cart",{}).get("last_order")
            return "No demo orders yet." if not oid else "Demo order "+oid+": "+c.execute(user,"track_order",{"order":oid})["status"]
        if low in ("reset","clear bag"):
            s=c.execute(user,"get_cart",{})
            items=s.get("blocked") or [x["id"] for x in s.get("cart",{}).get("items",[])]
            for key in items:c.execute(user,"set_quantity",{"dish":key,"quantity":0})
            return "Demo bag cleared."
        result=c.chat(c.Turn(text=text),user)
        t=result["history"][-1]
        out=t["reply"]
        if t["action"]=="search" and result["matches"]:
            out+="\n"+ "\n".join(f"{i}. {m['items'][0]['name']} — INR {m['total']} · {m['eta']} min" for i,m in enumerate(result["matches"],1))
            out+="\nReply ADD 1–4, then CHECKOUT."
        return out
      except (ValueError,KeyError,HTTPException) as exc:
        return "Cannot proceed: "+(str(exc.detail) if isinstance(exc,HTTPException) else str(exc))+". Review your bag or type HELP."

def config():
    return {k:os.getenv(k,"").strip() for k in ("WHATSAPP_ENABLED","WHATSAPP_APP_SECRET","WHATSAPP_VERIFY_TOKEN","WHATSAPP_ACCESS_TOKEN","WHATSAPP_PHONE_NUMBER_ID","WHATSAPP_GRAPH_VERSION","WHATSAPP_ALLOWED_SENDERS")}

def enabled(cfg):
    return cfg["WHATSAPP_ENABLED"]=="1" and all(cfg[k] for k in cfg if k!="WHATSAPP_ENABLED") and re.fullmatch(r"v\d+\.\d+",cfg["WHATSAPP_GRAPH_VERSION"]) and re.fullmatch(r"\d+",cfg["WHATSAPP_PHONE_NUMBER_ID"])

def claim(c,secret,sender,msgid):
    # Identify allowed test users without storing their phone numbers; deduplicate notifications.
    key=hmac.new(secret.encode(),sender.encode(),"sha256").hexdigest()
    with closing(c.connect()) as db,db:
        db.execute("CREATE TABLE IF NOT EXISTS wa_users (sender_hash TEXT PRIMARY KEY, token TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS wa_seen (id TEXT PRIMARY KEY)")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM wa_seen WHERE id=?",(msgid,)).fetchone():return None
        row=db.execute("SELECT token FROM wa_users WHERE sender_hash=?",(key,)).fetchone()
        if row:token=row[0]
        else:
            token=c.secrets.token_urlsafe(32)
            db.execute("INSERT INTO users VALUES (?,?)",(token,"{}"))
            db.execute("INSERT INTO wa_users VALUES (?,?)",(key,token))
        db.execute("INSERT INTO wa_seen VALUES (?)",(msgid,))
        return token

def deliver(cfg,to,text):
    url="https://graph.facebook.com/"+cfg["WHATSAPP_GRAPH_VERSION"]+"/"+cfg["WHATSAPP_PHONE_NUMBER_ID"]+"/messages"
    with httpx.Client(timeout=10,trust_env=False) as client:
        client.post(url,headers={"Authorization":"Bearer "+cfg["WHATSAPP_ACCESS_TOKEN"]},
          json={"messaging_product":"whatsapp","to":to,"type":"text","text":{"body":text[:4000]}}).raise_for_status()

def process(c,cfg,payload):
    allowed={x.strip().lstrip("+") for x in cfg["WHATSAPP_ALLOWED_SENDERS"].split(",") if x.strip()}
    if payload.get("object")!="whatsapp_business_account":return 0
    count=0
    for e in payload.get("entry",[]):
      for change in e.get("changes",[]):
        val=change.get("value",{})
        if str(val.get("metadata",{}).get("phone_number_id"))!=cfg["WHATSAPP_PHONE_NUMBER_ID"]:continue
        for msg in val.get("messages",[]):
            sender=str(msg.get("from",""))
            if sender not in allowed or not sender.isdigit() or msg.get("type")!="text":continue
            mid=msg.get("id","")
            if not isinstance(mid,str) or not 1<=len(mid)<=256:continue
            body=msg.get("text",{}).get("body","")
            if not isinstance(body,str) or not 1<=len(body)<=500:continue
            user=claim(c,cfg["WHATSAPP_APP_SECRET"],sender,mid)
            if not user:continue
            deliver(cfg,sender,reply(c,user,body))
            count+=1
    return count

def register(c):
    @c.app.get("/whatsapp-demo")
    def demo():
        return FileResponse(c.ROOT/"whatsapp.html",headers={"Content-Security-Policy":"default-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'"})
    @c.app.post("/whatsapp-demo/message")
    def message(turn:c.Turn,user=Depends(c.auth)):
        return {"reply":reply(c,user,turn.text),"mode":"simulated"}
    @c.app.get("/webhooks/whatsapp")
    def verify(request:Request):
        cfg=config()
        if not enabled(cfg):raise HTTPException(503,"WhatsApp connector disabled")
        q=request.query_params
        if q.get("hub.mode")!="subscribe" or not hmac.compare_digest(q.get("hub.verify_token",""),cfg["WHATSAPP_VERIFY_TOKEN"]):raise HTTPException(403,"Verification denied")
        return PlainTextResponse(q.get("hub.challenge",""))
    @c.app.post("/webhooks/whatsapp")
    async def inbound(request:Request):
        cfg=config()
        if not enabled(cfg):raise HTTPException(503,"WhatsApp connector disabled")
        raw=await request.body()
        if len(raw)>262144:raise HTTPException(413,"Payload too large")
        expected="sha256="+hmac.new(cfg["WHATSAPP_APP_SECRET"].encode(),raw,"sha256").hexdigest()
        if not hmac.compare_digest(request.headers.get("X-Hub-Signature-256",""),expected):raise HTTPException(403,"Invalid signature")
        try:
            payload=json.loads(raw); count=await run_in_threadpool(process,c,cfg,payload)
        except (ValueError,TypeError,AttributeError):raise HTTPException(400,"Invalid message payload")
        except httpx.HTTPError:raise HTTPException(502,"WhatsApp provider request failed")
        return {"processed":count}
