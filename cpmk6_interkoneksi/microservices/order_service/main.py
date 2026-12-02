"""Entry point FastAPI untuk Order Service (Port 8003)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from database import create_db_and_tables
from routers import internal, orders


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(
    title="ElektroMart — Order Service",
    description=(
        "Microservice 3 (Port 8003): Pembuatan dan pembacaan Order. "
        "Memiliki database terisolasi orders.db serta mengorkestrasi reservasi/kompensasi stok ke Catalog Service."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(orders.router)
app.include_router(internal.router)


@app.get("/", tags=["Info"])
def home() -> dict[str, str]:
    return {"architecture": "microservices", "service": "order_service", "docs": "/docs"}


@app.get("/health", tags=["Info"])
def health() -> dict[str, str]:
    return {"service": "order_service", "status": "ok"}
