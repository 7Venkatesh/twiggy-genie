import os, threading, json, secrets, sqlite3, time
from contextlib import closing
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Request, HTTPException, Depends, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

app = FastAPI(title="Twiggy Genie - Food assistant")
ROOT = Path(__file__).parent
DB = Path(os.getenv("DB_PATH",ROOT / "twiggy_v1.sqlite"))
import math

def load(name):
    rows = json.loads((ROOT / name).read_text(encoding="utf8"))
    index = {row["id"]:row for row in rows}
    if len(index)!=len(rows):
        raise ValueError("Duplicate ID in "+name)
    return index

STORES = load("restaurants.json")
MENU = load("dishes.json")
CENTRES = {"Bengaluru":(12.9716,77.5946),"Mumbai":(19.076,72.8777),
           "Delhi":(28.6139,77.209),"Hyderabad":(17.385,78.4867),
           "Chennai":(13.0827,80.2707),"Pune":(18.5204,73.8567)}

def travel(store,f):
    lat,lng = CENTRES[f["city"]] if f["lat"] is None else (f["lat"],f["lng"])
    a,b = map(math.radians,(lat,store["lat"]))
    h = math.sin((a-b)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(lng-store["lng"])/2)**2
    km = 12742*math.asin(math.sqrt(min(1,h)))
    return math.ceil(km*60/20)

def public(store):
    return {key:store[key] for key in ("id","name","city","cuisine","rating","is_open","open_hours")}

def connect():
    return sqlite3.connect(DB, isolation_level="IMMEDIATE")

def init():
    with closing(connect()) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS chats(owner TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users(token TEXT PRIMARY KEY, state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, owner TEXT, bill TEXT, created REAL);
        """)

init()

traffic={}
@app.middleware("http")
async def local(request: Request, call_next):
    if request.headers.get("origin") not in (None, "http://127.0.0.1:8000","http://localhost:8000",os.getenv("APP_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")):
        return Response(status_code=403)
    if request.url.path in ("/chat","/session","/whatsapp-demo/message","/voice/translate") and request.method=="POST":
        now=time.monotonic()
        ip=request.client.host if request.client else "local"
        recent=[t for t in traffic.get(ip,[]) if now-t<60]
        if len(recent)>=int(os.getenv("REQUEST_LIMIT","30")):
            return Response(status_code=429)
        if len(traffic)>4096:
            traffic.clear()
        traffic[ip]=recent+[now]
    result = await call_next(request)
    result.headers["Cache-Control"] = "public, max-age=3600" if request.url.path.startswith("/static/") else "no-store"
    if request.url.path=="/":
        result.headers["Content-Security-Policy"]="default-src 'self'; img-src 'self' https://tile.openstreetmap.org; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    return result

@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")

@app.post("/session")
def session():
    token = secrets.token_urlsafe(32)
    with closing(connect()) as db, db:
        db.execute("INSERT INTO users VALUES (?,?)", (token, '{}'))
    return {"token": token}

def auth(request: Request):
    scheme, _, token = request.headers.get("authorization","").partition(" ")
    with closing(connect()) as db:
        if scheme.lower() != "bearer" or not db.execute("SELECT 1 FROM users WHERE token=?", (token,)).fetchone():
            raise HTTPException(401, "Create a demo session first")
    return token

# Short explicit recordings only. Never store raw voice data or expose the API key.
voice_quota=[]
voice_quota_lock=threading.Lock()
@app.post("/voice/transcribe")
async def transcribe_voice(request:Request,user=Depends(auth)):
    import httpx
    key=os.getenv("GROQ_API_KEY")
    if not key:raise HTTPException(503,"Groq speech is not configured.")
    if request.headers.get("x-voice-consent")!="yes":raise HTTPException(400,"Confirm the recording upload first.")
    mime=request.headers.get("content-type","").split(";")[0]
    exts={"audio/webm":"webm","audio/ogg":"ogg","audio/mp4":"mp4","audio/wav":"wav"}
    if mime not in exts:raise HTTPException(415,"Unsupported audio format.")
    audio=bytearray()
    async for chunk in request.stream():
        audio.extend(chunk)
        if len(audio)>400000:raise HTTPException(413,"Please record a shorter request (15 seconds maximum).")
    if len(audio)<200:raise HTTPException(422,"No usable recording. Please try again.")
    now=time.monotonic()
    with voice_quota_lock:
        voice_quota[:]=[t for t in voice_quota if now-t<86400]
        if len(voice_quota)>=25 or sum(now-t<60 for t in voice_quota)>=4:
            raise HTTPException(429,"Speech demo quota reached. Use the browser mic or text instead.")
        voice_quota.append(now)
    try:
        async with httpx.AsyncClient(timeout=20,trust_env=False) as client:
            resp=await client.post("https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization":"Bearer "+key},
                files={"file":("request."+exts[mime],bytes(audio),mime)},
                data={"model":"whisper-large-v3-turbo","language":"en","response_format":"json","temperature":"0"})
            if resp.status_code==429:raise HTTPException(429,"Groq speech quota reached. Try text or browser voice.")
            resp.raise_for_status()
            text=resp.json().get("text","").strip()
            if not text or len(text)>500:raise HTTPException(422,"Could not get a short transcript. Try again.")
            return {"text":text}
    except (httpx.HTTPError,ValueError,TypeError):
        raise HTTPException(502,"Speech transcription unavailable. Try the browser mic or text.")
class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

class Restaurant(Empty):
    restaurant_id: str

class Add(Empty):
    dish_id: str
    quantity: int = Field(ge=1,le=20,default=1)

class Filters(Empty):
    city: Literal["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"] = "Bengaluru"
    address: str = Field(default="",max_length=120)
    lat: float | None = Field(default=None,ge=-90,le=90)
    lng: float | None = Field(default=None,ge=-180,le=180)
    query: str = Field(default="",max_length=100)
    diet: Literal["any","veg","jain"] = "any"
    avoid: list[Literal["peanut","egg","dairy","tree_nut","gluten","soy","shellfish"]] = Field(default_factory=list)
    budget: int = Field(ge=1, le=100000, default=300)
    minutes: int = Field(ge=1, le=180, default=30)
    min_rating: float = Field(default=0,ge=0,le=5)
    spice: int = Field(ge=0, le=5, default=0)

from genie import interpret

class Ask(Filters):
    text: str = Field(min_length=1,max_length=500)
    budget: int = Field(ge=1,le=100000,default=100000)
    minutes: int = Field(ge=1,le=180,default=180)

class Edit(Empty):
    dish: str
    quantity: int = Field(ge=0, le=20)

class Confirm(Empty):
    quote: str
    approved: bool

class Track(Empty):
    order: str

TOOLS = {
    "ask_genie": (Ask,"Interpret a meal request with profile filters. Returns suggestions or a question. Never adds or orders."),
    "get_menu": (Restaurant,"List catalogue dishes by restaurant_id, including availability. Raw menu, no preference filtering."),
    "add_to_cart": (Add,"Add quantity by dish_id using current constraints."),
    "list_restaurants": (Empty,"List restaurants in the active city."),
    "search_dishes": (Filters,"Replace all filters, invalidate preview and find matching dishes. Prices in INR, budget inclusive. Spice is minimum 0-5."),
    "get_cart": (Empty,"Read the cart and active constraints."),
    "set_quantity": (Edit,"Set absolute dish quantity. Zero removes a dish."),
    "preview_order": (Empty,"Show final bill and issue a 120-second quote. Ask the user before confirming."),
    "confirm_order": (Confirm,"Only after explicit user approval of the exact preview, create a simulated order. On ask_again request fresh approval and use the new quote."),
    "track_order": (Track,"Read status of your simulated order.")
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def bill(cart, f):
    if not cart:
        return dict(items=[], total=0, delivery=0, eta=0)
    lines = []
    for key, qty in cart.items():
        require(key in MENU, "Unknown dish")
        d = MENU[key]
        r = STORES[d["restaurant_id"]]
        require(r["city"]==f["city"],"Different city")
        require(r["is_open"], "Restaurant closed")
        require(d["veg_type"]=="veg" or f["diet"]=="any", "Diet mismatch")
        require(f["diet"]!="jain" or d["jain_friendly"], "Jain option required")
        require(isinstance(d.get("allergens"),list) and not set(f["avoid"]).intersection(d["allergens"]), "Allergen conflict or missing information")
        require(d["rating"]>=f.get("min_rating",0),"Rating below minimum")
        require(d["spice_level"]>=f["spice"], "Spice mismatch")
        lines.append(dict(id=key,name=d["name"],restaurant=r["name"],restaurant_id=r["id"],quantity=qty,price=d["price"],allergens=d["allergens"],spice=d["spice_level"],diet=d["veg_type"],rating=d["rating"]))
    require(len({x["restaurant_id"] for x in lines})==1, "Choose one restaurant per order")
    total = sum(x["price"]*x["quantity"] for x in lines)+20
    eta = max(MENU[k]["prep_minutes"] for k in cart)+travel(r,f)
    require(total<=f["budget"], "Over budget including delivery")
    require(eta<=f["minutes"], "Delivery too late")
    lat,lng=CENTRES[f["city"]] if f["lat"] is None else (f["lat"],f["lng"])
    destination=dict(city=f["city"],lat=lat,lng=lng,address=f.get("address") or "Delivery pin")
    pickup=dict(lat=r["lat"],lng=r["lng"],name=r["name"])
    return dict(items=lines, total=total, delivery=20, eta=eta,destination=destination,pickup=pickup)

locks=[threading.RLock() for _ in range(128)]

def ranked_menu(f,plan=None):
    result={}
    result["matches"]=[]
    alternatives=[]
    for k,d in MENU.items():
        store = STORES[d["restaurant_id"]]
        if store["city"]!=f["city"]:
            continue
        target=result["matches"]
        haystack=" ".join((k,d["name"],store["cuisine"]))
        if not plan or f["query"].strip().casefold()==store["name"].casefold():
            haystack+=" "+store["name"]
        if f["query"].strip().casefold() not in haystack.casefold():
            if plan and f["query"]=="chinese" and "soy" in f["avoid"]:
                target=alternatives
            elif plan and f["query"]=="chicken biryani" and "chicken" in d["name"].lower():
                target=alternatives
            else:
                continue
        if plan and f["query"]=="chinese" and "soy" in f["avoid"] and store["cuisine"]=="Chinese":
            # Missing soy labels alone cannot prove the absence of soy sauce.
            continue
        if not store["is_open"]:
            continue
        try:
            target.append(bill({k:plan["quantity"] if plan else 1},f))
        except ValueError:
            continue
    fallback=not result["matches"] and bool(alternatives)
    if fallback:
        result["matches"]=alternatives

    mode=plan.get("sort","rating") if plan else "rating"
    if plan and plan.get("light") and "sort" not in plan:
        mode="light"
    def rank(m):
        x=m["items"][0]
        primary={"price":m["total"],"expensive":-m["total"],"eta":m["eta"],
                 "rating":-x["rating"],"light":not any(w in x["name"].lower() for w in ("salad","sprouts","idli","khichdi","upma"))}
        return primary[mode],-x["rating"],m["total"],m["eta"],x["id"]
    return sorted(result["matches"],key=rank),fallback

def execute(user,name,args):
    with locks[hash(user)%len(locks)]:
        return dispatch(user,name,args)

def dispatch(user, name, args, plan=None):
    require(name in TOOLS, "Unknown tool")
    a = TOOLS[name][0].model_validate(args)
    if name=="ask_genie":
        opts=a.model_dump(exclude={"text"})
        plan=interpret(a.text,opts,STORES,MENU)
        if "kind" in plan:
            return {**plan,"matches":[]}
        a=Filters(**opts)
        name="search_dishes"
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        state = json.loads(db.execute("SELECT state FROM users WHERE token=?", (user,)).fetchone()[0])
        cart = state.setdefault("cart", {})
        f = state.setdefault("filters", Filters().model_dump())
        if name=="get_menu":
            require(a.restaurant_id in STORES,"Unknown restaurant")
            return dict(restaurant=public(STORES[a.restaurant_id]),dishes=[d for d in MENU.values() if d["restaurant_id"]==a.restaurant_id])
        if name=="list_restaurants":
            return dict(restaurants=[public(r) for r in STORES.values() if r["city"]==f["city"]])
        if name=="add_to_cart":
            qty = cart.get(a.dish_id,0)+a.quantity
            require(qty<=20,"Quantity too large")
            a = Edit(dish=a.dish_id,quantity=qty)
            name = "set_quantity"
        if name=="track_order":
            row = db.execute("SELECT bill,created FROM orders WHERE owner=? AND id=?", (user,a.order)).fetchone()
            require(row, "Unknown order")
            return order_view(a.order,*row)
        if name=="search_dishes":
            if not plan:
                db.execute("DELETE FROM chats WHERE owner=?",(user,))
            require((a.lat is None)==(a.lng is None),"Enter both coordinates")
            f = state["filters"] = a.model_dump()
            state.pop("preview",None)
            try:
                bill(cart,f)
            except ValueError:
                state["blocked"] = True
            else:
                state.pop("blocked",None)
        if name=="set_quantity":
            if a.quantity:
                cart[a.dish] = a.quantity
            else:
                cart.pop(a.dish,None)
            state.pop("preview",None)
            if not a.quantity and state.get("blocked"):
                try:
                    bill(cart,f)
                except ValueError:
                    pass
                else:
                    state.pop("blocked",None)
            else:
                bill(cart,f)
                state.pop("blocked",None)
        result = {"filters":f,"last_order":state.get("last_order")}
        if state.get("blocked"):
            require(name in ("search_dishes","get_cart","set_quantity"),"Remove conflicting items first")
            result.update(blocked=list(cart),warning="Cart conflicts with filters. Remove items before checkout.")
        else:
            result["cart"] = bill(cart,f)
        if name=="search_dishes":
            result["matches"],fallback=ranked_menu(f,plan)
            if plan:
                result["matches"]=result["matches"][:4]
                if fallback:
                    result.update(kind="alternative",message=f"I couldn't verify an exact {f['query']} match under your constraints. These are different options. Check ingredients before choosing.")
                elif result["matches"]:
                    result.update(kind="suggest",message="Choose a dish to add. Totals include delivery for the displayed quantity.")
                else:
                    result.update(kind="clarify",message=f"No exact match for {plan['quantity']} portion(s) within ₹{f['budget']} and {f['minutes']} minutes. Would you like another dish or a different limit?")
        if name=="preview_order":
            require(cart,"Empty cart")
            state["preview"] = dict(quote=secrets.token_urlsafe(18),expires=time.time()+120,bill=result["cart"])
            result.update(state["preview"])
        if name=="confirm_order":
            p = state.get("preview")
            require(a.approved and p and p["quote"]==a.quote and p["expires"]>time.time() and p["bill"]==result["cart"], "Fresh preview and approval required")
            if p["bill"]["total"]>2000 and not p.get("recheck"):
                p.update(recheck=True,quote=secrets.token_urlsafe(18))
                db.execute("UPDATE users SET state=? WHERE token=?", (json.dumps(state),user))
                return dict(ask_again=True,quote=p["quote"],bill=p["bill"])
            oid = secrets.token_hex(8)
            db.execute("INSERT INTO orders VALUES (?,?,?,?)",(oid,user,json.dumps(p["bill"]),time.time()))
            state.update(cart={},last_order=oid)
            state.pop("preview")
            result = dict(order=oid,status="Accepted",bill=p["bill"])
        db.execute("UPDATE users SET state=? WHERE token=?", (json.dumps(state),user))
        return result

@app.post("/api/{name}")
def api(name:str, args:dict, user=Depends(auth)):
    try:
        return execute(user,name,args)
    except ValueError as exc:
        raise HTTPException(422,"Invalid arguments" if isinstance(exc,ValidationError) else str(exc))

@app.post("/mcp")
def mcp(body:dict, user=Depends(auth)):
    method, params = body.get("method"), body.get("params",{})
    reply = dict(jsonrpc="2.0",id=body.get("id"))
    if "id" not in body:
        return Response(status_code=202)
    if not isinstance(params,dict):
        return dict(**reply,error=dict(code=-32602,message="Invalid params"))
    if method=="initialize":
        version=params.get("protocolVersion")
        result=dict(protocolVersion=version if version in ["2025-03-26","2025-06-18","2025-11-25"] else "2025-06-18",capabilities={"tools":{}},serverInfo={"name":"twiggy","version":"0.1"})
    elif method=="tools/list":
        result={"tools":[dict(name=k,description=v[1],inputSchema=v[0].model_json_schema()) for k,v in TOOLS.items()]}
    elif method=="tools/call":
        if not isinstance(params.get("name"),str) or params["name"] not in TOOLS:
            return dict(**reply,error=dict(code=-32602,message="Unknown tool"))
        try:
            data=execute(user,params["name"],params.get("arguments",{}))
            result=dict(content=[dict(type="text",text=json.dumps(data))],isError=False)
        except ValueError as exc:
            result=dict(content=[dict(type="text",text="Invalid arguments" if isinstance(exc,ValidationError) else str(exc))],isError=True)
    elif method=="ping":
        result={}
    else:
        return dict(**reply,error=dict(code=-32601,message="Unknown method"))
    return dict(**reply,result=result)

from fastapi.staticfiles import StaticFiles
from planner import resolve, SORT_LABELS
import re
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")

@app.get("/health")
def health():
    return {"status":"ok","dishes":len(MENU),"restaurants":len(STORES)}

from multilingual import normalize as normalize_language, spoken_reply

class TranslationRequest(Empty):
    language: Literal['en-IN','te-IN','hi-IN','kn-IN','ml-IN','ta-IN','mr-IN']='en-IN'
    text: str=Field(min_length=1,max_length=500)

@app.post("/voice/translate")
def voice_translate(a:TranslationRequest,user=Depends(auth)):
    from planner import translate_text
    raw=a.text.strip()
    if not raw:raise HTTPException(422,"Enter a request first.")
    # Local normalization is retained on provider failure for fully understood native text.
    local,locale,understood=normalize_language(raw,a.language)
    if locale=="en-IN" and raw.isascii():return {"english":raw,"engine":"English"}
    translated=translate_text(raw,locale)
    if translated:return {"english":translated,"engine":"Groq"}
    if understood and local!=raw and not re.search(r"[\u0900-\u0d7f]",local):
        return {"english":local,"engine":"Local"}
    raise HTTPException(422,"Translation unavailable. Please edit the English request manually.")

class Turn(Empty):
    original_text: str|None=Field(default=None,max_length=500)
    language: Literal['en-IN','te-IN','hi-IN','kn-IN','ml-IN','ta-IN','mr-IN']='en-IN'
    voice: bool=False
    text: str=Field(min_length=1,max_length=500)

def context(user):
    with closing(connect()) as db:
        row=db.execute("SELECT data FROM chats WHERE owner=?",(user,)).fetchone()
        return json.loads(row[0]) if row else {"history":[],"matches":[]}

@app.get("/chat")
def history(user=Depends(auth)):
    return context(user)

@app.post("/chat")
def chat(turn:Turn,user=Depends(auth)):
    with locks[hash(user)%len(locks)]:
        ctx=context(user)
        current=execute(user,"get_cart",{})
        text=turn.text.strip()
        if not text:
            raise HTTPException(422,"Enter a request")
        if turn.voice and (turn.language != "en-IN" or re.search(r"[\u0900-\u0d7f]",text)):
            raise HTTPException(422,"English voice commands only. Try English or type your request.")
        original=turn.original_text or text
        english=text if turn.original_text else None
        text,locale,understood=normalize_language(text,turn.language)
        if not understood and not turn.voice:
            from planner import translate_text
            translated=translate_text(original,locale)
            if translated:
                english=translated
                text,locale,understood=normalize_language(translated,locale)
        s=text.lower().strip(" .!?")
        engine="rules"
        action="clarify"
        pick=re.fullmatch(r"(?:add|choose|take) (?:the )?(?:option )?(first|second|third|fourth|[1-4])(?: one| to (?:my )?cart)?",s)
        blocked=False
        if not understood:
            msg="I could not safely interpret the full request. Try a simpler request or English."
            ctx["matches"]=[]
        elif (turn.voice or locale!="en-IN") and re.search(r"\b(add|choose|take|buy|confirm|checkout|pay|place order|remove|delete)\b",s) and not re.search(r"\b(remove|clear) (?:the )?(?:price|budget|time|rating) (?:limit|filter)\b",s):
            blocked=True
            msg="Voice is for finding food. Tap Add to change your bag and review it before checkout."
        elif pick:
            index=int(pick[1])-1 if pick[1].isdigit() else ["first","second","third","fourth"].index(pick[1])
            if index>=len(ctx["matches"]):
                msg="Which dish would you like? Search first, then say “add the first one”."
            else:
                item=ctx["matches"][index]["items"][0]
                try:
                    current=execute(user,"add_to_cart",dict(dish_id=item["id"],quantity=item["quantity"]))
                    msg=f"Added {item['quantity']} × {item['name']}. Review your bag before confirming."
                    action="add"
                except ValueError as err:
                    msg=str(err)
        elif re.search(r"\b(confirm|checkout|pay|place (?:my |the )?order)\b",s):
            msg="Open your bag to review the total and confirm there. No order was placed."
        else:
            f=current["filters"].copy()
            if "baseline_filters" not in ctx:
                # Direct menu/filter actions clear chat context. Capture their
                # preferences before chat adds transient constraints.
                if not ctx.get("searched"):
                    ctx["baseline_filters"]=f.copy()
                else:
                    # Upgrade old sessions: previous chat-only diet/quantity
                    # cannot be distinguished retroactively. Keep destination
                    # and exclusions, and use ordinary defaults elsewhere.
                    base=Filters().model_dump()
                    base.update({k:f[k] for k in ("city","address","lat","lng","avoid")})
                    ctx["baseline_filters"]=base
            if re.search(r"\b(cart|bag)\b",s):
                plan={"action":"cart"}
            elif "track" in s or "order status" in s:
                plan={"action":"track"}
            else:
                engine,plan=resolve(text,f,ctx,STORES,MENU,voice=turn.voice)
            if isinstance(plan,str):
                msg=plan
                ctx["matches"]=[]
            elif plan["action"]=="cart":
                action="cart"
                msg=current.get("warning") or ("Your bag totals ₹"+str(current["cart"]["total"]) if current["cart"]["items"] else "Your bag is empty.")
            elif plan["action"]=="track":
                action="track"
                msg=execute(user,"track_order",{"order":current["last_order"]})["status"] if current["last_order"] else "No orders yet."
            else:
                action="search"
                current=dispatch(user,"search_dishes",f,plan)
                matches=current.pop("matches")
                ctx.update(matches=matches,quantity=plan["quantity"],query=f["query"],searched=True,sort=plan["sort"])
                msg=current["message"]
                if matches and current["kind"]=="suggest":
                    msg=f"Here are {len(matches)} options for {plan['quantity']} in {f['city']}. Prices include delivery."
                if matches:
                    msg=SORT_LABELS[plan["sort"]]+". "+msg
        ctx["history"]=(ctx["history"]+[dict(user=original,english=english,reply=msg,engine=engine,action=action,language=locale,voice_reply=spoken_reply(locale,action,ctx["matches"],blocked))])[-12:]
        with closing(connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO chats VALUES (?,?)",(user,json.dumps(ctx)))
        return dict(**ctx,state=current)

@app.get("/browse")
def browse(user=Depends(auth)):
    with locks[hash(user)%len(locks)]:
        state=execute(user,"get_cart",{})
        f=state["filters"]
        ctx=context(user)
        mode=ctx.get("sort","rating")
        quantity=ctx.get("quantity",1)
        plan=dict(sort=mode,quantity=quantity) if ctx.get("searched") else None
        rows,fallback=ranked_menu(f,plan)
        for row in rows:
            row["cuisine"]=STORES[row["items"][0]["restaurant_id"]]["cuisine"]
        return dict(state=state,rows=rows,locations=[{k:r[k] for k in ("city","lat","lng","name")} for r in STORES.values() if r["is_open"]],sort=mode,quantity=quantity,alternative=fallback,active=bool(plan))

def order_view(oid,raw,created):
    elapsed=max(0,time.time()-created)
    status=["Accepted","Preparing","Out for delivery","Delivered"][min(3,int(elapsed/10))]
    return dict(order=oid,created=created,status=status,bill=json.loads(raw),
                progress=max(0,min(1,(elapsed-20)/10)))

@app.get("/orders")
def history_orders(user=Depends(auth)):
    with closing(connect()) as db:
        return [order_view(*r) for r in db.execute(
            "SELECT id,bill,created FROM orders WHERE owner=? ORDER BY created DESC LIMIT 40",(user,))]


# Optional channel shares the validated commerce tools.
import sys
from whatsapp_channel import register
register(sys.modules[__name__])
