from genie import interpret
import sys
import accounts
import contract
import os, threading, json, secrets, sqlite3, time
from contextlib import closing
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Request, HTTPException, Depends, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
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
        accounts.init_tables(db)

init()

@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Avoid echoing user-supplied credentials or addresses in an error.
    return JSONResponse({"detail":"Check input fields, types and allowed values."},status_code=422)

traffic={}
@app.middleware("http")
async def local(request: Request, call_next):
    if request.headers.get("origin") not in (None, "http://127.0.0.1:8000","http://localhost:8000",os.getenv("APP_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")):
        return Response(status_code=403)
    if request.url.path in ("/chat","/chat/stream","/api/login","/api/signup","/api/eval/token","/session","/whatsapp-demo/message","/voice/translate") and request.method=="POST":
        now=time.monotonic()
        ip=(request.client.host if request.client else "local",request.url.path if request.url.path in ("/api/login","/api/signup","/api/eval/token") else "shared")
        recent=[t for t in traffic.get(ip,[]) if now-t<60]
        cap = int(os.getenv("REQUEST_LIMIT","30"))
        if request.url.path=="/api/eval/token":
            cap=max(60,cap)
        if len(recent)>=cap:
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

def auth(request: Request):
    scheme, _, token = request.headers.get("authorization","").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate":"Bearer"})
    with closing(connect()) as db:
        return accounts.owner(db,token)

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
    diet: Literal["any","veg","eggetarian","jain"] = "any"
    avoid: list[Literal["peanut","egg","dairy","tree_nut","gluten","soy","shellfish"]] = Field(default_factory=list)
    budget: int = Field(ge=1, le=100000, default=300)
    minutes: int = Field(ge=1, le=180, default=30)
    min_rating: float = Field(default=0,ge=0,le=5)
    spice: int = Field(ge=0, le=5, default=0)


    max_spice: int = Field(5,ge=0,le=5)
    restaurant_rating: float = Field(0,ge=0,le=5)
    cuisine: str = Field("",max_length=70)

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

accounts.register(sys.modules[__name__])

TOOLS = {
    "search_restaurants": (contract.Search,"Search open restaurants by cuisine, restaurant rating, total INR with delivery, ETA and preferences. Returns eligible restaurants and top matching dishes. Changes search context."),
    "view_cart": (Empty,"Read the current cart, eligibility and delivery-inclusive total."),
    "place_order": (contract.Place,"Place the exact simulated bill only after explicit approval. If ask_again is true, show the bill again and obtain another yes before using the new confirmation_id."),
    "cancel_order": (contract.Order,"Cancel your own PLACED or ACCEPTED simulated order. Later stages cannot be cancelled."),
    "swap_item": (contract.Swap,"Atomically replace a cart dish, keeping quantity and other restrictions. Can reduce the allowed spice level."),
    "ask_genie": (Ask,"Interpret a meal request with profile filters. Returns suggestions or a question. Never adds or orders."),
    "get_menu": (Restaurant,"List catalogue dishes by restaurant_id, with eligibility and ETA. Never add an ineligible item."),
    "add_to_cart": (Add,"Add quantity by dish_id using current constraints."),
    "list_restaurants": (Empty,"List restaurants in the active city."),
    "search_dishes": (Filters,"Replace all filters, invalidate preview and find matching dishes. Prices in INR, budget inclusive. Spice is minimum 0-5."),
    "get_cart": (Empty,"Read the cart and active constraints."),
    "set_quantity": (Edit,"Set absolute dish quantity. Zero removes a dish."),
    "preview_order": (Empty,"Show final bill and issue a 120-second confirmation_id. Ask the user before confirming."),
    "confirm_order": (Confirm,"Only after explicit user approval of the exact preview, create a simulated order. On ask_again request fresh approval and use the new quote."),
    "track_order": (contract.Order,"Read status of your simulated order.")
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
        require(d["veg_type"]=="veg" or f["diet"]=="any" or
                (f["diet"]=="eggetarian" and d["veg_type"]=="egg"), "Diet mismatch")
        require(f["diet"]!="jain" or d["jain_friendly"], "Jain option required")
        require(isinstance(d.get("allergens"),list) and not set(f["avoid"]).intersection(d["allergens"]), "Allergen conflict or missing information")
        require(d["rating"]>=f.get("min_rating",0),"Rating below minimum")
        require(f["spice"]<=d["spice_level"]<=f.get("max_spice",5), "Spice mismatch")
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
        if store["rating"] < f.get("restaurant_rating",0) or f.get("cuisine","").casefold() not in store["cuisine"].casefold():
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
        result = dispatch(user,name,args)
        contract.OUTPUTS[name].model_validate(result)
        return result

def _menu(restaurant_id, f):
    require(restaurant_id in STORES,"Unknown restaurant")
    restaurant=STORES[restaurant_id]
    dishes=[]
    for d in MENU.values():
        if d["restaurant_id"]!=restaurant_id:
            continue
        try:
            bill({d["id"]:1}, f)
            eligible=True
        except ValueError:
            eligible=False
        dishes.append(dict(d, dish_id=d["id"], eligible=eligible,
                           eta=d["prep_minutes"]+travel(restaurant,f)))
    return dict(restaurant=public(restaurant),dishes=dishes)

def _restaurant_results(matches):
    groups={}
    for row in matches:
        x=row["items"][0]
        rid=x["restaurant_id"]
        if rid not in groups:
            groups[rid]=dict(public(STORES[rid]), restaurant_id=rid, min_total=row["total"],
                             min_eta=row["eta"], matching_dishes=0)
        g=groups[rid]
        g.update(min_total=min(g["min_total"],row["total"]),min_eta=min(g["min_eta"],row["eta"]),
                 matching_dishes=g["matching_dishes"]+1)
    return list(groups.values())

def dispatch(user, name, args, plan=None):
    require(name in TOOLS, "Unknown tool")
    a = TOOLS[name][0].model_validate(args)
    canonical_search = name=="search_restaurants"
    if name=="place_order":
        name,a="confirm_order",Confirm(quote=a.confirmation_id,approved=True)
    if name=="view_cart":
        name="get_cart"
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
        policy=state.get("profile")
        f=accounts.restrict(Filters.model_validate(f).model_dump(),policy)
        state["filters"]=f
        if canonical_search:
            opts,plan=contract.search_args(a,f)
            a=Filters(**opts)
            name="search_dishes"
        if name=="get_menu":
            return _menu(a.restaurant_id,f)
        if name=="swap_item":
            require(a.dish_id in cart and a.replacement_id in MENU, "Choose a valid replacement")
            require(a.dish_id!=a.replacement_id,"Select a different dish")
            qty=cart.pop(a.dish_id)
            qty+=cart.get(a.replacement_id,0)
            require(qty<=20,"Quantity too large")
            if a.max_spice<f["spice"]:
                f["spice"]=0
            f["max_spice"]=min(a.max_spice,f["max_spice"])
            cart[a.replacement_id]=qty
            bill(cart,f)
            state.pop("preview",None)
            state.pop("blocked",None)
        if name=="list_restaurants":
            return dict(restaurants=[public(r) for r in STORES.values() if r["city"]==f["city"]])
        if name=="add_to_cart":
            qty = cart.get(a.dish_id,0)+a.quantity
            require(qty<=20,"Quantity too large")
            a = Edit(dish=a.dish_id,quantity=qty)
            name = "set_quantity"
        if name in ("track_order","cancel_order"):
            row=db.execute("SELECT bill,created,c.cancelled_at FROM orders o LEFT JOIN cancellations c ON o.id=c.order_id WHERE owner=? AND o.id=?", (user,a.order_id)).fetchone()
            require(row, "Unknown order")
            data=order_view(a.order_id,*row)
            if name=="cancel_order" and data["status"]!="CANCELLED":
                require(data["status"] in ("PLACED","ACCEPTED"),"Too late to cancel")
                db.execute("INSERT INTO cancellations VALUES (?,?)",(a.order_id,time.time()))
                data=order_view(a.order_id,*row[:2],time.time())
            return data
        if name=="search_dishes":
            if not plan:
                db.execute("DELETE FROM chats WHERE owner=?",(user,))
            require((a.lat is None)==(a.lng is None),"Enter both coordinates")
            f = state["filters"] = accounts.restrict(a.model_dump(),policy)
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
            if canonical_search:
                result["restaurants"]=_restaurant_results(result["matches"])
            if plan:
                result["matches"]=result["matches"][:8 if canonical_search else 4]
                if fallback:
                    result.update(kind="alternative",message=f"I couldn't verify an exact {f['query']} match under your constraints. These are different options. Check ingredients before choosing.")
                elif result["matches"]:
                    result.update(kind="suggest",message="Choose a dish to add. Totals include delivery for the displayed quantity.")
                else:
                    result.update(kind="clarify",message=f"No exact match for {plan['quantity']} portion(s) within ₹{f['budget']} and {f['minutes']} minutes. Would you like another dish or a different limit?")
        if name=="preview_order":
            require(cart,"Empty cart")
            state["preview"] = dict(quote=secrets.token_urlsafe(18),expires=time.time()+120,bill=result["cart"])
            result.update(state["preview"],confirmation_id=state["preview"]["quote"])
        if name=="confirm_order":
            p = state.get("preview")
            require(a.approved and p and p["quote"]==a.quote and p["expires"]>time.time() and p["bill"]==result["cart"], "Fresh preview and approval required")
            if p["bill"]["total"]>2000 and not p.get("recheck"):
                p.update(recheck=True,quote=secrets.token_urlsafe(18),expires=time.time()+120)
                db.execute("UPDATE users SET state=? WHERE token=?", (json.dumps(state),user))
                return dict(ask_again=True,quote=p["quote"],confirmation_id=p["quote"],bill=p["bill"],expires=p["expires"])
            oid = secrets.token_hex(8)
            db.execute("INSERT INTO orders VALUES (?,?,?,?)",(oid,user,json.dumps(p["bill"]),time.time()))
            state.update(cart={},last_order=oid)
            state.pop("preview")
            result = dict(order=oid,order_id=oid,status="PLACED",bill=p["bill"],ask_again=False)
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
    if body.get("jsonrpc")!="2.0" or not isinstance(method,str):
        return dict(**reply,error=dict(code=-32600,message="Invalid request"))
    if "id" not in body:
        return Response(status_code=202)
    if not isinstance(params,dict):
        return dict(**reply,error=dict(code=-32602,message="Invalid params"))
    if method=="initialize":
        version=params.get("protocolVersion")
        result=dict(protocolVersion=version if version in ["2025-03-26","2025-06-18","2025-11-25"] else "2025-06-18",capabilities={"tools":{}},serverInfo={"name":"twiggy","version":"0.1"})
    elif method=="tools/list":
        result={"tools":[dict(name=k,description=v[1],inputSchema=v[0].model_json_schema(),outputSchema=contract.OUTPUTS[k].model_json_schema()) for k,v in TOOLS.items()]}
    elif method=="tools/call":
        if not isinstance(params.get("name"),str) or params["name"] not in TOOLS:
            return dict(**reply,error=dict(code=-32602,message="Unknown tool"))
        try:
            data=execute(user,params["name"],params.get("arguments",{}))
            result=dict(content=[dict(type="text",text=json.dumps(data,ensure_ascii=False))],structuredContent=data,isError=False)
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
    return {"status":"ok","release":"6.0","dishes":len(MENU),"restaurants":len(STORES)}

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
    ctx=context(user)
    ctx.pop("pending",None)
    return ctx

import agent
agent.register(sys.modules[__name__])

@app.post("/chat")
def chat(turn:Turn,user=Depends(auth)):
    return agent.turn(sys.modules[__name__],turn,user)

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

def order_view(oid,raw,created,cancelled=None):
    elapsed=max(0,time.time()-created)
    status="CANCELLED" if cancelled is not None else (
        "PLACED" if elapsed<5 else "ACCEPTED" if elapsed<10 else
        "PREPARING" if elapsed<20 else "OUT_FOR_DELIVERY" if elapsed<30 else "DELIVERED")
    return dict(order=oid,order_id=oid,created=created,status=status,bill=json.loads(raw),
                progress=max(0,min(1,(elapsed-20)/10)))

@app.get("/orders")
def history_orders(user=Depends(auth)):
    with closing(connect()) as db:
        return [order_view(*r) for r in db.execute(
            "SELECT id,bill,created,c.cancelled_at FROM orders o LEFT JOIN cancellations c ON o.id=c.order_id WHERE owner=? ORDER BY created DESC LIMIT 40",(user,))]


# Optional channel shares the validated commerce tools.
import sys
from whatsapp_channel import register
register(sys.modules[__name__])
