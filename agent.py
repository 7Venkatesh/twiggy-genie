"""A session-bound tool client. Language models may plan searches, never purchases."""
import asyncio
import json
import re
import time
from contextvars import ContextVar
from fastapi import Depends
from fastapi.responses import StreamingResponse
from genie import normalise_request, NUM, ALIASES

sink = ContextVar("tool_events", default=None)
ORDINALS = {"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"sixth":6,"seventh":7,"eighth":8}


def emit(event):
    if sink.get():
        sink.get()(event)


def find_line(items, text):
    for word, n in ORDINALS.items():
        if re.search(r"\b"+word+r"\b",text):
            return items[n-1] if n<=len(items) else None
    terms=set(re.findall("[a-z]+", text))-{"the","one","something","it","item"}
    named=[x for x in items if terms.intersection(re.findall("[a-z]+", x["name"].lower()))]
    if len(named)==1:
        return named[0]
    if len(items)==1 and not (terms-{"swap","replace","make","that","remove","delete","change","for","from","bag","cart","my","please","to","a",*NUM}):
        return items[0]
    return None


def receipt(bill, again=False):
    lines=", ".join(f"{x['quantity']} × {x['name']}" for x in bill["items"])
    labels=sorted({a for x in bill["items"] for a in x["allergens"]})
    prefix="Over ₹2,000. A second approval is required. " if again else ""
    return (f"{prefix}{lines} from {bill['items'][0]['restaurant']}. "
            f"₹{bill['total']-bill['delivery']} + ₹{bill['delivery']} delivery = ₹{bill['total']}. "
            f"ETA {bill['eta']} min to {bill['destination']['address']}, {bill['destination']['city']}. "
            f"Listed allergens: {', '.join(labels) or 'none'}. "
            "Place this simulated order? Type yes or no within 120 seconds.")


def turn(c, a, user):
    with c.locks[hash(user)%len(c.locks)]:
        ctx=c.context(user)
        pending=ctx.pop("pending",None)
        trace=[]
        start=time.perf_counter()

        def call(name, **args):
            t=time.perf_counter()
            event={"tool":name}
            try:
                result=c.execute(user,name,args)
                event["ok"]=True
                if "restaurants" in result:
                    event["summary"]=str(len(result["restaurants"]))+" restaurants"
                elif "bill" in result:
                    event["summary"]=result.get("status","Review")+" · ₹"+str(result["bill"]["total"])
                elif "cart" in result:
                    event["summary"]="₹"+str(result["cart"]["total"])+" in bag"
                else:
                    event["summary"]="Checked"
                return result
            except ValueError:
                event.update(ok=False,summary="Blocked")
                raise
            finally:
                event["ms"]=round((time.perf_counter()-t)*1000,1)
                trace.append(event)
                emit({"type":"tool",**event})

        current=call("view_cart")
        text=a.text.strip()
        if not text:
            raise c.HTTPException(422,"Enter a request")
        if a.voice and (a.language!="en-IN" or re.search(r"[\u0900-\u0d7f]",text)):
            raise c.HTTPException(422,"English voice commands only.")
        original=a.original_text or text
        english=text if a.original_text else None
        text,locale,understood=c.normalize_language(text,a.language)
        if not understood and not a.voice:
            from planner import translate_text
            translated=translate_text(original,locale)
            if translated:
                english=translated
                text,locale,understood=c.normalize_language(translated,locale)
        s=normalise_request(text).strip(" .!?")
        engine="rules"
        blocked=False
        action="clarify"
        items=current.get("cart",{}).get("items",[])
        last=current.get("last_order")
        pick=re.fullmatch(r"(?:add|choose|take) (?:the )?(?:option )?(first|second|third|fourth|fifth|sixth|seventh|eighth|[1-8])(?: one)?(?: to (?:my )?(?:cart|bag))?",s)
        qty=re.fullmatch(r"(?:make (?:it|that)|change (?:it|quantity) to) (\d+|[a-z]+)(?: portions?)?",s)
        edit=re.match(r"^(?:swap|replace|change) (.+?) (?:for|with|to) (.+)$",s)
        accept=s in ("yes","yes please","yes confirm","yes, confirm","yes confirm the order")
        try:
            if not understood:
                msg="I could not verify the whole request. Could you rephrase it in English?"
                ctx["matches"]=[]
            elif a.voice and (accept or re.search(r"\b(add|choose|take|buy|confirm|checkout|pay|place order|remove|delete|swap|replace|cancel|change)\b",s) or (items and qty)):
                blocked=True
                msg="Voice searches only. Use the bag or typed chat for cart changes and confirmation."
            elif accept:
                if not pending:
                    msg="There is no active preview. Type checkout to review the exact bill first."
                else:
                    r=call("place_order",confirmation_id=pending)
                    if r["ask_again"]:
                        ctx["pending"]=r["confirmation_id"]
                        msg=receipt(r["bill"],True)
                        action="preview"
                    else:
                        msg=f"Simulated order #{r['order_id'][-5:]} placed. No payment taken."
                        action="placed"
                        ctx["matches"]=[]
                    current=call("view_cart")
            elif s in ("no","no thanks","never mind","stop","cancel") and pending:
                msg="Preview dismissed. No order was placed."
                action="dismiss"
            elif re.fullmatch(r"(?:please )?cancel (?:my |the |last |my last )?order",s):
                if last:
                    r=call("cancel_order",order_id=last)
                    msg="Order #"+last[-5:]+" is "+r["status"]+"."
                    action="cancel"
                else:
                    msg="No orders yet."
            elif re.fullmatch(r"(?:checkout|check out|review(?: my)? (?:order|cart)|preview(?: order)?|confirm(?: order)?|place (?:my |the )?order|pay|order now)",s):
                p=call("preview_order")
                ctx["pending"]=p["confirmation_id"]
                msg=receipt(p["bill"])
                action="preview"
                ctx["matches"]=[]
            elif pick:
                i=ORDINALS.get(pick[1],int(pick[1]) if pick[1].isdigit() else 0)-1
                if i>=len(ctx["matches"]):
                    msg="Which dish should I add? Choose a visible option or use its Add button."
                else:
                    x=ctx["matches"][i]["items"][0]
                    current=call("add_to_cart",dish_id=x["id"],quantity=x["quantity"])
                    msg=f"Added {x['quantity']} × {x['name']}. Type checkout to review your bag."
                    action="add"
            elif items and qty:
                n=int(qty[1]) if qty[1].isdigit() else NUM.get(qty[1],0)
                if len(items)!=1 or not 1<=n<=20:
                    msg="Which item and quantity between 1 and 20 should I use?"
                else:
                    current=call("set_quantity",dish=items[0]["id"],quantity=n)
                    msg=f"Changed {items[0]['name']} to {n}. Bag total ₹{current['cart']['total']}."
                    action="edit"
                    ctx["matches"]=[]
                    ctx["quantity"]=n
            elif re.match(r"^(?:remove|delete) ",s) and not re.search(r"filter|limit",s):
                x=find_line(items,s)
                if not x:
                    msg="Which item in your bag should I remove?"
                else:
                    current=call("set_quantity",dish=x["id"],quantity=0)
                    msg=f"Removed {x['name']}."
                    action="edit"
                    ctx["matches"]=[]
            elif edit:
                x=find_line(items,edit[1])
                ctx["matches"]=[]
                if not x:
                    msg="Which item in your bag should I replace?"
                elif re.search(r"\b(?:no|avoid|without|allerg\w*|under|within|except|excluding)\b",edit[2]):
                    msg="Please set those restrictions in Preferences first. Which dish should I swap in?"
                else:
                    mild=bool(re.search("less spicy|milder|mild|less hot",edit[2]))
                    cap=x["spice"]-1 if mild else current["filters"].get("max_spice",5)
                    query=re.sub(r"\b(something|a|the|less spicy|milder|mild|less hot|one|option|please)\b","",edit[2]).strip()
                    f=dict(current["filters"],query=query,max_spice=cap)
                    if mild:
                        f["spice"]=0
                    opts=[]
                    for d in c.MENU.values():
                        if d["id"]==x["id"] or d["spice_level"]>cap or query not in d["name"].lower():
                            continue
                        if d["restaurant_id"]!=x["restaurant_id"] and len(items)>1:
                            continue
                        cart={k["id"]:k["quantity"] for k in items if k!=x}
                        if d["id"] in cart:
                            continue
                        cart[d["id"]]=x["quantity"]
                        try:
                            b=c.bill(cart,f)
                        except ValueError:
                            continue
                        opts.append((d["restaurant_id"]!=x["restaurant_id"],-d["rating"],b["total"],d["id"]))
                    if not opts:
                        msg="No suitable swap fits your current restrictions. Would you like another option?"
                    else:
                        key=min(opts)[3]
                        current=call("swap_item",dish_id=x["id"],replacement_id=key,max_spice=cap)
                        v=c.MENU[key]
                        msg=(f"Replaced {x['name']} with {x['quantity']} × {v['name']} "
                             f"(spice {v['spice_level']}/5). Total ₹{current['cart']['total']}.")
                        action="edit"
            elif re.search(r"\b(cart|bag)\b",s):
                action="cart"
                msg=current.get("warning") or (f"Your bag totals ₹{current['cart']['total']}. Type checkout to review." if items else "Your bag is empty.")
            elif "track" in s or "order status" in s:
                action="track"
                msg=call("track_order",order_id=last)["status"] if last else "No orders yet."
            else:
                f=current["filters"].copy()
                ctx.setdefault("baseline_filters",f.copy())
                if re.search(r"\b(?:my usual|order again|last meal|reorder)\b",s):
                    if last:
                        old=call("track_order",order_id=last)
                        if old["status"]=="CANCELLED":
                            text="something nice"
                        else:
                            dish=old["bill"]["items"][0]["name"].split(" (")[0]
                            text=dish+" "+re.sub(r"\b(?:my usual|order again|last meal|reorder)\b","",s)
                    else:
                        text="something nice"
                engine,plan=c.resolve(text,f,ctx,c.STORES,c.MENU,voice=a.voice)
                if re.search(r"\b(?:i am|i'm|i’m|im) (?:a )?(?:vegetarian|veg|jain)\b",s):
                    ctx["baseline_filters"]["diet"]=f["diet"]
                if isinstance(plan,str):
                    msg=plan
                    ctx["matches"]=[]
                elif plan["action"]=="cart":
                    action="cart"
                    msg=current.get("warning") or f"Bag total ₹{current['cart']['total']}."
                elif plan["action"]=="track":
                    action="track"
                    msg=call("track_order",order_id=last)["status"] if last else "No orders yet."
                else:
                    action="search"
                    current=call("search_restaurants",city=f["city"],query=f["query"],diet=f["diet"],
                        min_dish_rating=f["min_rating"],max_price=f["budget"],max_eta=f["minutes"],
                        min_spice=f["spice"],max_spice=f.get("max_spice",5),exclude_allergens=f["avoid"],
                        quantity=plan["quantity"],sort=plan["sort"])
                    matches=current.pop("matches")
                    current.pop("restaurants")
                    ctx.update(matches=matches,quantity=plan["quantity"],query=f["query"],searched=True,sort=plan["sort"])
                    msg=current["message"]
                    if matches and current["kind"]=="suggest":
                        msg=f"Here are {len(matches)} options for {plan['quantity']} in {f['city']}. Prices include delivery."
                    if matches:
                        msg=c.SORT_LABELS[plan["sort"]]+". "+msg
        except ValueError as exc:
            msg="I couldn't make that change. "+("Please check the selected values." if isinstance(exc,c.ValidationError) else str(exc))+"."
            action="clarify"
        entry=dict(user=original,english=english,reply=msg,engine=engine,action=action,
                   language=locale,voice_reply=c.spoken_reply(locale,action,ctx["matches"],blocked),
                   trace=trace,elapsed_ms=round((time.perf_counter()-start)*1000,1))
        ctx["history"]=(ctx["history"]+[entry])[-12:]
        with c.closing(c.connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO chats VALUES (?,?)",(user,json.dumps(ctx)))
        ctx.pop("pending",None)
        return dict(**ctx,state=current)


def register(c):
    @c.app.post("/chat/stream")
    async def stream(a:c.Turn, user=Depends(c.auth)):
        async def events():
            loop=asyncio.get_running_loop()
            queue=asyncio.Queue()
            def work():
                key=sink.set(lambda event: loop.call_soon_threadsafe(queue.put_nowait,event))
                try:
                    result=turn(c,a,user)
                    for sentence in re.split(r"(?<=\.)\s+",result["history"][-1]["reply"]):
                        emit({"type":"text","value":sentence+" "})
                    emit({"type":"done","data":result})
                except Exception:
                    emit({"type":"error","message":"Could not complete this request. Check your bag before retrying."})
                finally:
                    sink.reset(key)
            task=asyncio.create_task(asyncio.to_thread(work))
            try:
                while True:
                    obj=await queue.get()
                    yield "data: "+json.dumps(obj)+"\n\n"
                    if obj["type"] in ("error","done"):
                        break
            finally:
                await task
        return StreamingResponse(events(),media_type="text/event-stream",headers={"X-Accel-Buffering":"no"})

    @c.app.get("/orders/{order_id}/events")
    async def track(order_id:str,user=Depends(c.auth)):
        async def events():
            prev=None
            for _ in range(36):
                try:
                    row=await asyncio.to_thread(c.execute,user,"track_order",{"order_id":order_id})
                except ValueError:
                    break
                if row["status"]!=prev:
                    prev=row["status"]
                    yield "data: "+json.dumps({"order_id":order_id,"status":prev})+"\n\n"
                if prev in ("CANCELLED","DELIVERED"):
                    break
                await asyncio.sleep(1)
        return StreamingResponse(events(),media_type="text/event-stream",headers={"X-Accel-Buffering":"no"})
