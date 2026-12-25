import secrets
from datetime import timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError

from .config import JWT_SECRET, PUBLIC_URL
from .db import LoginSession, Restaurant, SessionLocal, User, now
from . import config, commerce
from .controls import limit
from .guards import expand_allergens

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe())
CITY_ALIASES = {"bangalore": "bengaluru", "bombay": "mumbai", "madras": "chennai"}


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "nonveg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = "Hyderabad"
    budget: int | None = Field(default=None, gt=0)

    address_label: str | None = Field(default=None, max_length=80)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def location(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both latitude and longitude")
        return self

    @field_validator("diet", mode="before")
    @classmethod
    def normalize(cls, value):
        name = str(value).lower().replace("-", "").replace(" ", "")
        return {"vegetarian": "veg", "nonvegetarian": "nonveg", "egg": "eggetarian"}.get(name, name)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class Signup(Login, Profile):
    pass


def apply_profile(db, user, body):
    def canonical(city):
        key = city.strip().casefold()
        return CITY_ALIASES.get(key, key)

    for (city,) in db.query(Restaurant.city).distinct():
        if canonical(city) == canonical(body.city):
            user.city, user.diet, user.budget = city, body.diet, body.budget
            user.address_label, user.lat, user.lon = body.address_label, body.lat, body.lon
            user.allergens = sorted(expand_allergens(body.allergens))
            return
    raise HTTPException(422, "City unavailable")


def issue(db, uid, session=None, evaluation=False):
    if session is None:
        session = LoginSession(id=secrets.token_urlsafe(), user_id=uid, expires_at=now() + timedelta(days=7))
        db.add(session)
    session.access_id, session.refresh_id = secrets.token_urlsafe(), secrets.token_urlsafe()
    db.flush()

    def encode(kind, jti, expires):
        return jwt.encode(dict(sub=str(uid), aud="twiggy", sid=session.id, kind=kind, jti=jti, exp=expires),
                          JWT_SECRET, algorithm="HS256")

    access = encode("access", session.access_id, now() + (timedelta(days=1) if evaluation else timedelta(minutes=15)))
    return access, encode("refresh", session.refresh_id, session.expires_at)


def claims(token, kind="access"):
    try:
        value = jwt.decode(token, JWT_SECRET, algorithms=["HS256"], audience="twiggy",
                           options={"require": ["exp", "sub", "sid", "kind", "jti"]})
        if value["kind"] == kind:
            return value
    except (jwt.InvalidTokenError, ValueError, TypeError):
        pass


def token_id(token):
    value = claims(token)
    if value:
        with SessionLocal() as db:
            row = db.get(LoginSession, value["sid"])
            if row and not row.revoked and row.access_id == value["jti"] and str(row.user_id) == value["sub"]:
                return row.user_id


def get_db():
    with SessionLocal.begin() as db:
        yield db


def bearer(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token if scheme.lower() == "bearer" else request.cookies.get("twiggy", "")


# Finish the transaction before sending a token, cookie or cart response.
# A client can reuse its connection immediately after receiving the body.
database = Depends(get_db, scope="function")


def current_user(request: Request, db=database):
    uid = token_id(bearer(request))
    if not uid or not (user := db.get(User, uid)):
        raise HTTPException(401, "Sign in first")
    request.state.uid = uid
    return user


@router.get("/profile", response_model=Profile)
def profile(user=Depends(current_user)):
    return user


@router.put("/profile", response_model=Profile)
def edit_profile(body: Profile, user=Depends(current_user), db=database):
    commerce.lock_user(db, user)
    old = user.city
    apply_profile(db, user, body)
    if old != user.city and db.get(commerce.CartMember, user.id):
        raise HTTPException(409, "Finish the group order before changing city")
    return user


def signed_in(db, response, user, session=None):
    access, refresh = issue(db, user.id, session)
    for key, value, age in (("twiggy", access, 900), ("twiggy_refresh", refresh, 604800)):
        response.set_cookie(key, value, httponly=True, samesite="strict",
                            secure=PUBLIC_URL.startswith("https:"), max_age=age)
    return user


@router.post("/refresh", response_model=Profile)
def refresh(request: Request, response: Response, db=database):
    value = claims(request.cookies.get("twiggy_refresh", ""), "refresh")
    if not value:
        raise HTTPException(401, "Sign in again")
    active = db.query(LoginSession).filter_by(id=value["sid"], revoked=False, refresh_id=value["jti"])
    if not active.update({"refresh_id": None}, synchronize_session=False):
        raise HTTPException(401, "Refresh token is no longer valid")
    session = db.get(LoginSession, value["sid"])
    return signed_in(db, response, db.get(User, session.user_id), session)


@router.post("/signup", response_model=Profile)
def signup(body: Signup, request: Request, response: Response, db=database):
    limit("signup:" + request.client.host, 10)
    user = User(email=body.email.casefold(), password_hash=hasher.hash(body.password))
    apply_profile(db, user, body)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return signed_in(db, response, user)


@router.post("/login", response_model=Profile)
def login(body: Login, request: Request, response: Response, db=database):
    limit("login:" + request.client.host, 20)
    user = db.query(User).filter_by(email=body.email.casefold()).first()
    try:
        hasher.verify(user.password_hash if user else DUMMY_HASH, body.password)
    except VerificationError:
        raise HTTPException(401, "Invalid email or password")
    return signed_in(db, response, user)


@router.post("/logout")
def logout(request: Request, response: Response, db=database):
    for value in (claims(bearer(request)), claims(request.cookies.get("twiggy_refresh", ""), "refresh")):
        if value:
            db.query(LoginSession).filter_by(id=value["sid"]).update({"revoked": True})
    response.delete_cookie("twiggy_refresh")
    response.delete_cookie("twiggy")


@router.post("/eval/token")
def eval_token(body: Profile, request: Request, response: Response, db=database):
    """Create a fresh simulator identity. A token never grants another user's profile."""
    response.headers["Cache-Control"] = "no-store"
    public = config.JUDGE_MODE == "public" and not config.EVAL_ADMIN_KEY
    if config.JUDGE_MODE not in ("standard", "public"):
        raise HTTPException(403, "Evaluation disabled")
    if public:
        if config.LLM_API_KEY:
            raise HTTPException(403, "Public evaluation unavailable with external inference")
        limit("judge:" + request.client.host, 60)
        limit("judge:global-minute", 120)
        limit("judge:global-hour", 500, seconds=3600)
    elif not config.EVAL_ENABLED or (config.PRODUCTION and not config.EVAL_ADMIN_KEY):
        raise HTTPException(403, "Evaluation disabled")
    if config.EVAL_ADMIN_KEY and not secrets.compare_digest(
            request.headers.get("X-Eval-Admin-Key", ""), config.EVAL_ADMIN_KEY):
        raise HTTPException(403, "Evaluation key required")
    user = User(email=f"eval-{secrets.token_hex(12)}@test.local", password_hash=DUMMY_HASH)
    apply_profile(db, user, body)
    db.add(user)
    db.flush()
    return {"token": issue(db, user.id, evaluation=True)[0]}
