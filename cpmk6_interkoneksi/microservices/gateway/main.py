"""Entry point FastAPI untuk API Gateway ElektroMart (Port 8080)."""

from fastapi import FastAPI

from routers import proxy

app = FastAPI(
    title="ElektroMart — API Gateway (Microservices)",
    description=(
        "Praktikum CPMK-6 Bagian B: Satu pintu masuk (Port 8080) menuju "
        "Identity Service (8001), Catalog Service (8002), dan Order Service (8003), "
        "dilengkapi health check paralel dan API Composition."
    ),
    version="1.0.0",
)

app.include_router(proxy.router)


@app.get("/", tags=["Gateway"])
def home() -> dict[str, str]:
    return {
        "architecture": "microservices-gateway",
        "service": "api_gateway",
        "docs": "/docs",
        "health": "/gateway/health",
    }
