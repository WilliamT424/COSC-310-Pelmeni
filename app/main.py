from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.error_handlers import register_error_handlers
from app.routers import auth, carts, customers, deliveries, general, orders, reports, restaurants

app = FastAPI()
register_error_handlers(app)

for module in (general, restaurants, auth, customers, carts, orders, deliveries, reports):
    app.include_router(module.router)

# Basic frontend, served from the same origin as the API (open http://127.0.0.1:8000/ui/)
app.mount("/ui", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="ui")
