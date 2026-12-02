"""Entry point FastAPI untuk Arsitektur Monolitik ElektroMart (Port 8000)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from database import create_db_and_tables, engine
from routers import auth, orders, products, suppliers, users
from seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        seed_demo_data(session)
    yield


app = FastAPI(
    title="ElektroMart API — Arsitektur Monolitik",
    description=(
        "Praktikum CPMK-6 Bagian A: Seluruh domain (Auth/User, Supplier, Produk, Order) "
        "berada dalam satu aplikasi FastAPI dan satu database SQLite."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(suppliers.router)
app.include_router(products.router)
app.include_router(orders.router)


@app.get("/", tags=["Info"])
def home() -> dict[str, str]:
    return {
        "architecture": "monolith",
        "service": "elektromart-monolith",
        "docs": "/docs",
    }


@app.get("/health", tags=["Info"])
def health() -> dict[str, str]:
    return {"architecture": "monolith", "service": "elektromart-monolith", "status": "ok"}
