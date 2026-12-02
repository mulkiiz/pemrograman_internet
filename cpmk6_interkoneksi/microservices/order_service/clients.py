"""HTTP client asinkron untuk komunikasi Order Service -> Catalog Service."""

from fastapi import HTTPException, status
import httpx

from config import CATALOG_SERVICE_URL, HTTP_TIMEOUT_SECONDS, INTERNAL_API_KEY


async def reserve_stock(items_payload: list[dict[str, int]]) -> dict:
    """Meminta Catalog Service memvalidasi produk, mengambil harga asli, dan mengurangi stok."""
    url = f"{CATALOG_SERVICE_URL}/internal/products/reserve"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                url,
                json={"items": items_payload},
                headers={"X-Internal-Key": INTERNAL_API_KEY},
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timeout saat menghubungi Catalog Service untuk reservasi stok",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog Service tidak tersedia saat proses checkout",
        ) from exc

    if resp.status_code in (status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT):
        detail = resp.json().get("detail", "Reservasi stok ditolak Catalog Service")
        raise HTTPException(status_code=resp.status_code, detail=detail)

    if resp.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Catalog Service mengembalikan status {resp.status_code}",
        )

    return resp.json()


async def release_stock(items_payload: list[dict[str, int]]) -> bool:
    """Aksi kompensasi (Saga Rollback): membatalkan pengurangan stok di Catalog Service."""
    url = f"{CATALOG_SERVICE_URL}/internal/products/release"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                url,
                json={"items": items_payload},
                headers={"X-Internal-Key": INTERNAL_API_KEY},
            )
        return resp.status_code == status.HTTP_200_OK
    except httpx.HTTPError:
        return False
