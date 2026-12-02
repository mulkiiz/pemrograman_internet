"""Entry point FastAPI untuk Identity Service (Port 8001)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from database import create_db_and_tables, engine
from routers import auth, internal, suppliers, users
from seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        seed_demo_data(session)
    yield


app = FastAPI(
    title="ElektroMart — Identity Service",
    description=(
        "Microservice 1 (Port 8001): Autentikasi JWT, manajemen User, dan manajemen Supplier. "
        "Memiliki database terisolasi identity.db."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(suppliers.router)
app.include_router(internal.router)


@app.get("/", tags=["Info"])
def home() -> dict[str, str]:
    return {"architecture": "microservices", "service": "identity_service", "docs": "/docs"}


@app.get("/health", tags=["Info"])
def health() -> dict[str, str]:
    return {"service": "identity_service", "status": "ok"}
