"""Reverse proxy dan API Composition (aggregator) pada API Gateway."""

import asyncio
import time
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Form, Header, HTTPException, Request, Response, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
    OAuth2PasswordBearer,
)
import httpx

from config import (
    CATALOG_SERVICE_URL,
    GATEWAY_TIMEOUT_SECONDS,
    HTTP_TIMEOUT_SECONDS,
    IDENTITY_SERVICE_URL,
    INTERNAL_API_KEY,
    ORDER_SERVICE_URL,
)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)
manual_bearer_scheme = HTTPBearer(
    scheme_name="ManualBearerToken",
    description="Tempel nilai access_token dari POST /auth/token tanpa awalan 'Bearer '.",
    auto_error=False,
)


def _auth_dependency(
    _oauth2: Annotated[str | None, Depends(oauth2_scheme)],
    _manual: Annotated[HTTPAuthorizationCredentials | None, Depends(manual_bearer_scheme)],
) -> None:
    """Memastikan Swagger UI menampilkan tombol Authorize pada endpoint terproteksi."""
    return None


async def _forward(
    request: Request,
    service_name: str,
    base_url: str,
    target_path: str,
) -> Response:
    """Meneruskan HTTP request ke microservice tujuan dengan penanganan timeout dan error jaringan."""
    url = f"{base_url}{target_path}"
    headers: dict[str, str] = {}
    for key in ("authorization", "content-type", "accept", "x-simulate-failure"):
        if key in request.headers:
            headers[key] = request.headers[key]

    body = await request.body()
    try:
        async with httpx.AsyncClient(timeout=GATEWAY_TIMEOUT_SECONDS) as client:
            upstream = await client.request(
                method=request.method,
                url=url,
                params=request.query_params,
                headers=headers,
                content=body if body else None,
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Gateway timeout saat menghubungi {service_name}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{service_name} sedang tidak tersedia",
        ) from exc

    media_type = upstream.headers.get("content-type", "application/json")
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=media_type,
    )


async def _check_service_health(name: str, base_url: str) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.get(f"{base_url}/health")
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "service": name,
            "url": base_url,
            "status": "up" if resp.status_code == 200 else f"degraded ({resp.status_code})",
            "latency_ms": elapsed_ms,
        }
    except httpx.HTTPError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "service": name,
            "url": base_url,
            "status": "down",
            "latency_ms": elapsed_ms,
            "error": type(exc).__name__,
        }


# --- Gateway Diagnostic & Aggregation Endpoints ---

@router.get("/gateway/health", tags=["Gateway"])
async def gateway_health() -> dict[str, Any]:
    """Memeriksa kesehatan seluruh microservice secara paralel menggunakan asyncio.gather."""
    results = await asyncio.gather(
        _check_service_health("identity_service", IDENTITY_SERVICE_URL),
        _check_service_health("catalog_service", CATALOG_SERVICE_URL),
        _check_service_health("order_service", ORDER_SERVICE_URL),
    )
    all_up = all(item["status"] == "up" for item in results)
    return {
        "gateway": "up",
        "overall_status": "healthy" if all_up else "degraded",
        "services": results,
    }


@router.get(
    "/gateway/orders/{order_id}/detail",
    tags=["Gateway"],
    dependencies=[Depends(_auth_dependency)],
)
async def gateway_order_detail(request: Request, order_id: int) -> dict[str, Any]:
    """API Composition: menggabungkan data Order, Buyer (Identity), dan Produk (Catalog) secara paralel."""
    auth_header = request.headers.get("authorization")
    headers = {"authorization": auth_header} if auth_header else {}

    try:
        async with httpx.AsyncClient(timeout=GATEWAY_TIMEOUT_SECONDS) as client:
            order_resp = await client.get(
                f"{ORDER_SERVICE_URL}/orders/{order_id}", headers=headers
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timeout saat mengambil data order dari Order Service",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Order Service sedang tidak tersedia",
        ) from exc

    if order_resp.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=order_resp.status_code,
            detail=order_resp.json().get("detail", "Gagal mengambil data order"),
        )

    order_data = order_resp.json()
    buyer_id = order_data["buyer_id"]
    product_ids = sorted({item["product_id"] for item in order_data.get("items", [])})
    internal_headers = {"X-Internal-Key": INTERNAL_API_KEY}

    async def fetch_buyer() -> dict[str, Any] | None:
        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
                r = await client.get(
                    f"{IDENTITY_SERVICE_URL}/internal/users/{buyer_id}",
                    headers=internal_headers,
                )
            return r.json() if r.status_code == 200 else None
        except httpx.HTTPError:
            return None

    async def fetch_product(pid: int) -> tuple[int, dict[str, Any] | None]:
        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
                r = await client.get(
                    f"{CATALOG_SERVICE_URL}/internal/products/{pid}",
                    headers=internal_headers,
                )
            return pid, (r.json() if r.status_code == 200 else None)
        except httpx.HTTPError:
            return pid, None

    buyer_task = fetch_buyer()
    product_tasks = [fetch_product(pid) for pid in product_ids]
    results = await asyncio.gather(buyer_task, *product_tasks)

    buyer_info = results[0]
    product_map = dict(results[1:])

    enriched_items = []
    for item in order_data.get("items", []):
        prod = product_map.get(item["product_id"])
        enriched_items.append(
            {
                **item,
                "sku": prod["sku"] if prod else None,
                "category": prod["category"] if prod else None,
                "catalog_status": "available" if prod else "unavailable (degraded)",
            }
        )

    return {
        "order_id": order_data["id"],
        "created_at": order_data["created_at"],
        "total_amount": order_data["total_amount"],
        "buyer": buyer_info or {"id": buyer_id, "status": "unavailable (degraded)"},
        "items": enriched_items,
    }


# --- Proxy Routes ke Identity Service (8001) ---

@router.post("/auth/token", tags=["Authentication"])
async def proxy_login(
    username: str = Form(...),
    password: str = Form(...),
) -> Response:
    url = f"{IDENTITY_SERVICE_URL}/auth/token"
    try:
        async with httpx.AsyncClient(timeout=GATEWAY_TIMEOUT_SECONDS) as client:
            upstream = await client.post(
                url,
                data={"username": username, "password": password},
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Gateway timeout saat menghubungi Identity Service",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity Service sedang tidak tersedia",
        ) from exc

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )


@router.get("/auth/me", tags=["Authentication"], dependencies=[Depends(_auth_dependency)])
async def proxy_me(request: Request) -> Response:
    return await _forward(request, "Identity Service", IDENTITY_SERVICE_URL, "/auth/me")


@router.post("/users", status_code=201, tags=["Users"], dependencies=[Depends(_auth_dependency)])
async def proxy_create_user(request: Request, _payload: dict[str, Any] = Body(...)) -> Response:
    return await _forward(request, "Identity Service", IDENTITY_SERVICE_URL, "/users")


@router.get("/users", tags=["Users"], dependencies=[Depends(_auth_dependency)])
async def proxy_list_users(request: Request) -> Response:
    return await _forward(request, "Identity Service", IDENTITY_SERVICE_URL, "/users")


@router.post("/suppliers", status_code=201, tags=["Suppliers"], dependencies=[Depends(_auth_dependency)])
async def proxy_create_supplier(request: Request, _payload: dict[str, Any] = Body(...)) -> Response:
    return await _forward(request, "Identity Service", IDENTITY_SERVICE_URL, "/suppliers")


@router.get("/suppliers", tags=["Suppliers"], dependencies=[Depends(_auth_dependency)])
async def proxy_list_suppliers(request: Request) -> Response:
    return await _forward(request, "Identity Service", IDENTITY_SERVICE_URL, "/suppliers")


@router.get("/suppliers/{supplier_id}", tags=["Suppliers"], dependencies=[Depends(_auth_dependency)])
async def proxy_get_supplier(request: Request, supplier_id: int) -> Response:
    return await _forward(
        request, "Identity Service", IDENTITY_SERVICE_URL, f"/suppliers/{supplier_id}"
    )


@router.put("/suppliers/{supplier_id}", tags=["Suppliers"], dependencies=[Depends(_auth_dependency)])
async def proxy_update_supplier(
    request: Request, supplier_id: int, _payload: dict[str, Any] = Body(...)
) -> Response:
    return await _forward(
        request, "Identity Service", IDENTITY_SERVICE_URL, f"/suppliers/{supplier_id}"
    )


@router.delete("/suppliers/{supplier_id}", tags=["Suppliers"], dependencies=[Depends(_auth_dependency)])
async def proxy_delete_supplier(request: Request, supplier_id: int) -> Response:
    return await _forward(
        request, "Identity Service", IDENTITY_SERVICE_URL, f"/suppliers/{supplier_id}"
    )


# --- Proxy Routes ke Catalog Service (8002) ---

@router.get("/products", tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_list_products(request: Request) -> Response:
    return await _forward(request, "Catalog Service", CATALOG_SERVICE_URL, "/products")


@router.get("/products/{product_id}", tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_get_product(request: Request, product_id: int) -> Response:
    return await _forward(
        request, "Catalog Service", CATALOG_SERVICE_URL, f"/products/{product_id}"
    )


@router.get("/supplier/products", tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_my_products(request: Request) -> Response:
    return await _forward(
        request, "Catalog Service", CATALOG_SERVICE_URL, "/supplier/products"
    )


@router.post("/products", status_code=201, tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_create_product(request: Request, _payload: dict[str, Any] = Body(...)) -> Response:
    return await _forward(request, "Catalog Service", CATALOG_SERVICE_URL, "/products")


@router.put("/products/{product_id}", tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_update_product(
    request: Request, product_id: int, _payload: dict[str, Any] = Body(...)
) -> Response:
    return await _forward(
        request, "Catalog Service", CATALOG_SERVICE_URL, f"/products/{product_id}"
    )


@router.delete("/products/{product_id}", tags=["Products"], dependencies=[Depends(_auth_dependency)])
async def proxy_delete_product(request: Request, product_id: int) -> Response:
    return await _forward(
        request, "Catalog Service", CATALOG_SERVICE_URL, f"/products/{product_id}"
    )


# --- Proxy Routes ke Order Service (8003) ---

@router.post("/orders", status_code=201, tags=["Orders"], dependencies=[Depends(_auth_dependency)])
async def proxy_create_order(
    request: Request,
    _payload: dict[str, Any] = Body(...),
    x_simulate_failure: Annotated[str | None, Header()] = None,
) -> Response:
    return await _forward(request, "Order Service", ORDER_SERVICE_URL, "/orders")


@router.get("/orders", tags=["Orders"], dependencies=[Depends(_auth_dependency)])
async def proxy_list_orders(request: Request) -> Response:
    return await _forward(request, "Order Service", ORDER_SERVICE_URL, "/orders")


@router.get("/orders/{order_id}", tags=["Orders"], dependencies=[Depends(_auth_dependency)])
async def proxy_get_order(request: Request, order_id: int) -> Response:
    return await _forward(
        request, "Order Service", ORDER_SERVICE_URL, f"/orders/{order_id}"
    )
