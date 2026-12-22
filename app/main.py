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

from . import auth, commerce
from .db import Chat, SessionLocal
from .guards import Refused
from .mcp_server import mcp, mcp_app
from .seed import seed


@asynccontextmanager
async def lifespan(app):
    seed()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth.router)
account = Depends(auth.current_user)
database = Depends(auth.get_db)


@app.exception_handler(Refused)
async def refused(request, error):
    return JSONResponse({"code": error.code, "detail": error.reason}, status_code=409)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static/index.html")


@app.get("/healthz")
def health():
    return {"ok": True}


@app.get("/api/restaurants")
def search(query: str = "", max_price: int | None = None, min_spice: int = 0,
           include_closed: bool = False, user=account, db=database):
    return commerce.search(db, user, query, max_price, min_spice, include_closed)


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


@app.post("/api/cart")
def edit(body: Edit, user=account, db=database):
    return commerce.add_to_cart(db, user, **body.model_dump())


@app.post("/api/orders/preview")
def preview(user=account, db=database):
    return commerce.preview(db, user)


class Place(BaseModel):
    confirmation_id: str
    acknowledged_warnings: list[str] = []


@app.post("/api/orders")
def place(body: Place, user=account, db=database):
    return commerce.place(db, user, **body.model_dump())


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
    db.commit()

    async def changes():
        current = initial
        while True:
            yield event(current)
            if current["status"] in ("DELIVERED", "CANCELLED"):
                return
            while True:
                await asyncio.sleep(1)
                with SessionLocal() as session:
                    latest = commerce.status(session, user, order_id)
                if latest["status"] != current["status"]:
                    current = latest
                    break

    return StreamingResponse(changes(), media_type="text/event-stream")


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.get("/api/chat")
def history(user=account, db=database):
    chat = db.get(Chat, user.id)
    if not chat:
        return {"messages": [], "order_id": None}
    return {"messages": chat.messages, "order_id": chat.state.get("order_id")}


@app.post("/api/chat")
def chat(body: Message, request: Request, user=account, db=database):
    db.commit()

    async def stream():
        try:
            async for item in run_turn(user.id, auth.bearer(request), body.message):
                yield event(item)
        except Exception:
            logging.exception("Chat failed")
            yield event(dict(type="error", text="Chat interrupted. Check your cart before retrying."))

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


app.mount("/", mcp_app)
