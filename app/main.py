import asyncio
import json
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from .agent import run_turn

from . import auth, commerce, generation, semantic
from .db import Chat, SessionLocal, Order, as_utc, now
from .controls import audit, refusal, limit
from .guards import Refused
from .mcp_server import mcp, mcp_app
from .seed import seed


@asynccontextmanager
async def lifespan(app):
    seed()
    await asyncio.to_thread(semantic.initialize)
    await asyncio.to_thread(generation.initialize)
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth.router)
account = Depends(auth.current_user)
database = auth.database


@app.exception_handler(Refused)
def refused(request, error):
    refusal(getattr(request.state, "uid", None), "rest", error.code)
    return JSONResponse({"code": error.code, "detail": error.reason}, status_code=409)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static/index.html")


@app.get("/shop.js", include_in_schema=False)
def javascript():
    return FileResponse(Path(__file__).parent / "static/shop.js", media_type="text/javascript")


@app.get("/voice-worker.js", include_in_schema=False)
def voice_worker():
    return FileResponse(Path(__file__).parent / "static/voice-worker.js", media_type="text/javascript")


@app.get("/healthz")
def health():
    return {"ok": True}


@app.get("/api/restaurants")
def search(query: str = "", max_price: int | None = None, min_spice: int = 0,
           include_closed: bool = False, sort_by: Literal["eta", "price", "spice"] = "eta", user=account, db=database):
    return commerce.search(db, user, query, max_price, min_spice, include_closed, sort_by=sort_by)


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user=account, db=database):
    return commerce.menu(db, user, restaurant_id)


@app.get("/api/cart")
def cart(user=account, db=database):
    return commerce.get_cart(db, user)


class Edit(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: Literal["add", "set"] = "add"
    allergens: list[str] = []
    note: str | None = Field(None, max_length=120)


@app.post("/api/cart")
def edit(body: Edit, user=account, db=database):
    return commerce.add_to_cart(db, user, **body.model_dump())


class Group(BaseModel):
    code: str | None = Field(None, min_length=6, max_length=6)


class Promo(BaseModel):
    code: str = Field(max_length=40)


@app.post("/api/cart/group")
def group(body: Group, user=account, db=database):
    limit(f"group:{user.id}", 15)
    return commerce.group(db, user, body.code)


@app.delete("/api/cart/group")
def leave_group(user=account, db=database):
    return commerce.leave_group(db, user)


@app.post("/api/cart/promo")
def promo(body: Promo, user=account, db=database):
    return commerce.apply_promo(db, user, body.code)


@app.delete("/api/cart")
def clear(user=account, db=database):
    return commerce.clear_cart(db, user)


@app.get("/api/orders")
def orders(user=account, db=database):
    return commerce.list_orders(db, user)


@app.post("/api/orders/{order_id}/reorder")
def reorder(order_id: str, user=account, db=database):
    return commerce.reorder(db, user, order_id)


@app.post("/api/orders/preview")
def preview(user=account, db=database):
    view = commerce.preview(db, user)
    audit(db, user.id, "rest", "preview", total=view["total"])
    return view


class Place(BaseModel):
    confirmation_id: str
    acknowledged_warnings: list[str] = []


@app.post("/api/orders")
def place(body: Place, user=account, db=database):
    view = commerce.place(db, user, **body.model_dump())
    audit(db, user.id, "rest", "placement", total=view["total"])
    return view


@app.get("/api/orders/{order_id}")
def status(order_id: str, user=account, db=database):
    return commerce.status(db, user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def cancel(order_id: str, user=account, db=database):
    return commerce.status(db, user, order_id, cancel=True)


def event(data):
    return f"data: {json.dumps(data)}\n\n"


@app.get("/api/orders/{order_id}/live")
def live(order_id: str, user=account, db=database):
    initial = commerce.status(db, user, order_id)
    created = as_utc(db.get(Order, order_id).created_at)

    async def changes():
        current = initial
        while True:
            yield event(current)
            if current["status"] in ("DELIVERED", "CANCELLED"):
                return
            elapsed = (now() - created).total_seconds()
            await asyncio.sleep(commerce.SECONDS_PER_STAGE - elapsed % commerce.SECONDS_PER_STAGE)
            with SessionLocal() as session:
                current = commerce.status(session, user, order_id)

    return StreamingResponse(changes(), media_type="text/event-stream")


class Message(BaseModel):
    locale: Literal["en-IN", "hi-IN"] = "en-IN"
    message: str = Field(min_length=1, max_length=2000)


@app.get("/api/chat")
def history(user=account, db=database):
    chat = db.get(Chat, user.id)
    if not chat:
        return {"messages": [], "order_id": None}
    return {"messages": chat.messages, "order_id": chat.state.get("order_id")}


@app.post("/api/chat")
def chat(body: Message, request: Request, user=account, db=database):
    limit(f"chat:{user.id}", 30)

    async def stream():
        try:
            async for item in run_turn(user.id, auth.bearer(request), body.message, body.locale):
                yield event(item)
        except Exception:
            logging.exception("Chat failed")
            yield event(dict(type="error", text="Chat interrupted. Check your cart before retrying."))

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


app.mount("/", mcp_app)
