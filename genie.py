"""Offline constraint extraction. No access to evaluation labels or store descriptions."""
import re
import unicodedata

ALIASES = {
    "peanut": "peanuts?|groundnuts?|moongphali", "tree_nut": "tree nuts?|tree_nut|cashews?|almonds?|walnuts?|pistachios?", "egg": "eggs?",
    "dairy": "dairy|milk", "gluten": "gluten", "soy": "soy|soya",
    "shellfish": "shellfish|prawns?|shrimp|crab"
}
NUM = {"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"ten":10}

def normalise_request(text):
    s = unicodedata.normalize("NFKC",text).lower()
    s = re.sub(r"\b(\d+)\s*(?:rupees?|rs)?\s*(?:ke andar|se kam|ke neeche)\b",r"under \1",s)
    s = re.sub(r"\b(?:teekha|teekhi|tikha|teekhe)\b","spicy",s)
    s = re.sub(r"\b(?:sasta|sasti|sabse sasta)\b","cheapest",s)
    s = re.sub(r"\b(?:shakahari|shaakahari)\b","vegetarian",s)
    s = re.sub(r"\b(?:bina|mat daalo)\b","without",s)
    s = re.sub(r"\b(peanuts?|moongphali|dairy|gluten|eggs?|soy|milk)\s+(?:nahi|mat|ke bina)\b",r"without \1",s)
    s = re.sub(r"\b(?:aur|ya)\b","and",s)
    s = re.sub(r"\bnon[- ]veg(?:etarian)?\b","nonveg",s)
    s = re.sub(r"\b(?:no |avoid |without |exclude )nuts?\b","without peanuts and tree nuts",s)
    s = re.sub(r"\b(?:no|avoid|without|exclude) (?:any |all )","without ",s)
    s = re.sub(r"\b(?:allergy to|intolerant to|can't have|cannot have)\b","allergic to",s)
    s = re.sub(r"\bwith(?:out)? no\b","without",s)
    allergens="(?:"+"|".join(ALIASES.values())+")"
    # Distribute an exclusion over a whole list, including Oxford commas.
    group=rf"\b(?:without|no|avoid|exclude|allergic to)\s+{allergens}\b(?:(?:\s*,\s*(?:(?:or|and)\s+)?|\s+(?:and|or)\s+|\s*[/&+]\s*){allergens}\b)+"
    def expand(m):
        return " ".join("allergic to "+a[0] for a in re.finditer(rf"\b{allergens}\b",m[0]))
    return re.sub(group,expand,s)


def interpret(text, f, stores, menu):
    s = " ".join(normalise_request(text).strip(" .!?").split())
    def stop(message, kind="clarify"):
        return {"kind":kind, "message":message}
    if re.search(r"\b(jain|vegetarian|veg)\b",s.replace("non-veg","nonveg").replace("non veg","nonveg")):
        f["diet"] = "jain" if "jain" in s or f["diet"]=="jain" else "veg"
    if "eggetarian" in s and f["diet"]=="any":
        f["diet"]="eggetarian"
    for key, pat in ALIASES.items():
        if re.search(rf"\b(?:without |no |avoid |allergic to |exclude )(?:{pat})\b|\b(?:{pat})[- ]free\b",s):
            f["avoid"]=sorted(set(f["avoid"])|{key})
    if "allerg" in s and not any(re.search(rf"allergic to (?:{p})\b",s) for p in ALIASES.values()):
        return stop("I can't verify that allergy from the available labels.","refuse")
    if re.search(r"\b(less spicy|not spicy|mild|no spice|low spice)\b",s):
        f["spice"]=0
        f["max_spice"]=2
    elif "spicy" in s:
        f["spice"]=max(4,f["spice"])
        f["max_spice"]=5
    price=re.search(r"(under|below|within|budget|up to|max) *[₹]? *(?:rs\.? *)?(\d+)\b(?! *min)",s)
    mins=re.search(r"(\d+) *min",s)
    if price and not re.match(r" *min",s[price.end():]):
        f["budget"]=min(f["budget"],int(price[2])-int(price[1] in ("under","below")))
    if mins:
        f["minutes"]=min(f["minutes"],int(mins[1]))
    if min(f["budget"],f["minutes"])<1:
        return stop("What positive budget and delivery time should I use?")
    qty=re.search(r"(?:^|order |get me |for )(\d+|"+'|'.join(NUM)+r")\b(?! *min)",s)
    n=(int(qty[1]) if qty[1].isdigit() else NUM[qty[1]]) if qty else 1
    if not 1<=n<=20:
        return stop("How many portions between 1 and 20 do you need?")
    source=re.search(r"\bfrom ([^,]+)",s)
    if source:
        name=source[1].strip()
        if not any(r["city"]==f["city"] and r["name"].lower()==name for r in stores.values()):
            return stop("I couldn't find that restaurant in this city. Which other restaurant should I try?")
        f["query"]=name
    else:
        names={d["name"].split(" (")[0].lower() for d in menu.values()}
        names.update(["chicken biryani","dessert","chinese","biryani","paneer","dosa","salad","noodles","chicken","rice","prawn","egg","fish","mutton"])
        cleaned=s.replace("biryanis","biryani")
        for pat in ALIASES.values():
            cleaned=re.sub(rf"\b(?:without |no |avoid |allergic to |exclude )(?:{pat})\b|\b(?:{pat})[- ]free\b","",cleaned)
        f["query"]=max((w for w in names if re.search(r"\b"+re.escape(w)+r"s?\b",cleaned)),key=len,default="")
        if not f["query"] and not re.search(r"\b(spicy|lunch|dinner|breakfast|jain|vegetarian|veg|food)\b",s):
            return stop("Which dish or cuisine would you like, and for how many people?")
    for key in f["avoid"]:
        if re.search(rf"\b(?:{ALIASES[key]})\b",f["query"]):
            return stop(f"That request conflicts with your {key} exclusion. Please choose another dish.","refuse")
    return {"quantity":n,"light":"light" in s}
