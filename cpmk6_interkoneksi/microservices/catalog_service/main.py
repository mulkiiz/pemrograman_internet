"""Entry point FastAPI untuk Catalog Service (Port 8002)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from database import create_db_and_tables, engine
from routers import internal, products
from seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        seed_demo_data(session)
    yield


app = FastAPI(
    title="ElektroMart — Catalog Service",
    description=(
        "Microservice 2 (Port 8002): Katalog produk, harga, dan stok. "
        "Memiliki database terisolasi catalog.db serta endpoint reservasi/kompensasi stok."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(products.router)
app.include_router(internal.router)


@app.get("/", tags=["Info"])
def home() -> dict[str, str]:
    return {"architecture": "microservices", "service": "catalog_service", "docs": "/docs"}


@app.get("/health", tags=["Info"])
def health() -> dict[str, str]:
    return {"service": "catalog_service", "status": "ok"}
