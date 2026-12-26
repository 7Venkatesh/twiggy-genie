"""Stable user IDs, revocable bearer sessions and independently stored food policies."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing
from typing import Literal

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

City = Literal["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"]
Allergen = Literal["peanut","egg","dairy","tree_nut","gluten","soy","shellfish"]
Diet = Literal["veg","jain","eggetarian","nonveg"]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    city: City
    diet: Diet
    allergens: list[Allergen] = Field(default_factory=list, max_length=7)
    budget: int = Field(default=500, ge=1, le=100000)
    address: str = Field(default="", max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def pair(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Both coordinates required")
        return self

    def filters(self):
        data = self.model_dump(exclude={"allergens"})
        return dict(data, diet="any" if self.diet=="nonveg" else self.diet,
                    avoid=sorted(set(self.allergens)), minutes=180)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=150, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: SecretStr = Field(min_length=10, max_length=128)


class Signup(Login):
    profile: Profile


def init_tables(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS accounts (
        email TEXT PRIMARY KEY, uid TEXT NOT NULL UNIQUE, salt BLOB NOT NULL, digest BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions (
        digest BLOB PRIMARY KEY, uid TEXT NOT NULL, expires INTEGER NOT NULL);
    CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires);
    CREATE TABLE IF NOT EXISTS cancellations (
        order_id TEXT PRIMARY KEY, cancelled_at REAL NOT NULL);
    """)


def password_hash(password, salt):
    return hashlib.scrypt(password.get_secret_value().encode(), salt=salt, n=16384,
                          r=8, p=5, dklen=32, maxmem=64*1024*1024)


def token_hash(token):
    return hashlib.sha256(token.encode()).digest()


def issue(db, uid):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES (?,?,?)",
               (token_hash(token), uid, int(time.time())+86400))
    return {"token": token}


def owner(db, token):
    row = db.execute("SELECT uid FROM sessions WHERE digest=? AND expires>?",
                     (token_hash(token), time.time())).fetchone()
    if not row:
        raise HTTPException(401, "Sign in or create a demo session first",
                            headers={"WWW-Authenticate":"Bearer"})
    return row[0]


def restrict(f, profile):
    """Profile is a ceiling. A tool can only request stricter restrictions."""
    if not profile:
        return f
    p = Profile.model_validate(profile).filters()
    if f["city"] != p["city"]:
        raise ValueError("Change city in the profile before searching there")
    ranks = ["any","eggetarian","veg","jain"]
    f.update(diet=max((p["diet"], f["diet"]), key=ranks.index),
             avoid=sorted(set(p["avoid"]) | set(f["avoid"])),
             budget=min(p["budget"], f["budget"]),
             address=p["address"], lat=p["lat"], lng=p["lng"])
    return f


def create(c, db, profile=None, kind="guest"):
    uid = secrets.token_hex(20)
    state = {"kind":kind}
    if profile:
        state.update(profile=profile.model_dump(), filters=c.Filters(**profile.filters()).model_dump())
    db.execute("INSERT INTO users VALUES (?,?)", (uid, json.dumps(state)))
    return uid


def register(c):
    @c.app.post("/session")
    def session():
        with closing(c.connect()) as db, db:
            return issue(db, create(c,db))

    @c.app.post("/api/eval/token")
    def eval_token(profile: Profile):
        with closing(c.connect()) as db, db:
            return issue(db, create(c, db, profile, "eval"))

    @c.app.post("/api/signup")
    def signup(a: Signup):
        salt = secrets.token_bytes(16)
        digest = password_hash(a.password, salt)
        try:
            with closing(c.connect()) as db, db:
                uid = create(c, db, a.profile, "account")
                db.execute("INSERT INTO accounts VALUES (?,?,?,?)",
                           (a.email.lower(), uid, salt, digest))
                return issue(db, uid)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "This email is already registered")

    @c.app.post("/api/login")
    def login(a: Login):
        with closing(c.connect()) as db, db:
            row = db.execute("SELECT uid,salt,digest FROM accounts WHERE email=?",
                             (a.email.lower(),)).fetchone()
            digest = password_hash(a.password, row[1] if row else bytes(16))
            if not row or not hmac.compare_digest(digest, row[2]):
                raise HTTPException(401, "Incorrect email or password")
            return issue(db,row[0])

    @c.app.post("/api/logout")
    def logout(request:Request, user=Depends(c.auth)):
        with closing(c.connect()) as db, db:
            db.execute("DELETE FROM sessions WHERE digest=?",
                       (token_hash(request.headers["authorization"].partition(" ")[2]),))
        return {"ok":True}

    @c.app.get("/api/profile")
    def get_profile(user=Depends(c.auth)):
        with closing(c.connect()) as db:
            state = json.loads(db.execute("SELECT state FROM users WHERE token=?", (user,)).fetchone()[0])
            return {"kind":state.get("kind","guest"), "profile":state.get("profile")}

    @c.app.post("/api/profile")
    def update_profile(p:Profile, user=Depends(c.auth)):
        with c.locks[hash(user)%len(c.locks)], closing(c.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            state = json.loads(db.execute("SELECT state FROM users WHERE token=?", (user,)).fetchone()[0])
            if state.get("kind")=="eval":
                raise HTTPException(403, "Evaluation profiles are fixed")
            state.update(profile=p.model_dump(), filters=c.Filters(**p.filters()).model_dump())
            state.pop("preview", None)
            try:
                c.bill(state.get("cart",{}),state["filters"])
                state.pop("blocked",None)
            except ValueError:
                state["blocked"]=True
            db.execute("UPDATE users SET state=? WHERE token=?", (json.dumps(state), user))
            db.execute("DELETE FROM chats WHERE owner=?", (user,))
        return p
