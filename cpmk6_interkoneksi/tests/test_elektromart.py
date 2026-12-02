"""Pengujian integrasi otomatis untuk Monolitik dan Microservis ElektroMart."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time

import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent


def _wait_ready(url: str, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            resp = httpx.get(url, timeout=1.0)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise TimeoutError(f"Service pada {url} tidak siap dalam {timeout} detik")


def _spawn_uvicorn(cwd: Path, port: int, env: dict[str, str]) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def _kill_process_tree(proc: subprocess.Popen[str]) -> None:
    """Menghentikan wrapper venv beserta proses anak Uvicorn pada Windows."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def _login(base_url: str, username: str, password: str) -> str:
    resp = httpx.post(
        f"{base_url}/auth/token",
        data={"username": username, "password": password},
        timeout=5.0,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _run_shared_contract_suite(base_url: str) -> None:
    """Menguji seluruh aturan bisnis ElektroMart pada endpoint target (Monolitik maupun Gateway)."""
    # 1. Tanpa token harus 401
    assert httpx.get(f"{base_url}/products", timeout=5.0).status_code == 401

    # 2. Login semua role dan cek /auth/me
    t_admin = _login(base_url, "admin", "AdminMart!2026")
    t_sup1 = _login(base_url, "supplier1", "Supplier1!2026")
    t_sup2 = _login(base_url, "supplier2", "Supplier2!2026")
    t_buy1 = _login(base_url, "buyer1", "Buyer1!2026")
    t_buy2 = _login(base_url, "buyer2", "Buyer2!2026")

    assert httpx.get(f"{base_url}/auth/me", headers=_auth(t_admin), timeout=5.0).json()["role"] == "admin"
    assert httpx.get(f"{base_url}/auth/me", headers=_auth(t_sup1), timeout=5.0).json()["role"] == "supplier"
    assert httpx.get(f"{base_url}/auth/me", headers=_auth(t_buy1), timeout=5.0).json()["role"] == "buyer"

    # 3. Admin membuat user baru (role admin harus ditolak 422; role supplier/buyer 201)
    r_bad_role = httpx.post(
        f"{base_url}/users",
        headers=_auth(t_admin),
        json={"username": "hacker_admin", "password": "Password!123", "role": "admin"},
        timeout=5.0,
    )
    assert r_bad_role.status_code == 422

    r_new_user = httpx.post(
        f"{base_url}/users",
        headers=_auth(t_admin),
        json={"username": "supplier3", "password": "Supplier3!2026", "role": "supplier"},
        timeout=5.0,
    )
    assert r_new_user.status_code == 201
    new_uid = r_new_user.json()["id"]

    # Buyer tidak boleh membuat user atau melihat daftar user
    assert httpx.get(f"{base_url}/users", headers=_auth(t_buy1), timeout=5.0).status_code == 403

    # 4. Admin membuat profil supplier untuk supplier3, lalu coba hapus supplier1 (harus 409 karena punya produk)
    r_new_sup = httpx.post(
        f"{base_url}/suppliers",
        headers=_auth(t_admin),
        json={"user_id": new_uid, "name": "CV Sensor Mandiri", "contact": "0812-3000-0003"},
        timeout=5.0,
    )
    assert r_new_sup.status_code == 201
    sup3_id = r_new_sup.json()["id"]

    assert httpx.delete(f"{base_url}/suppliers/1", headers=_auth(t_admin), timeout=5.0).status_code == 409
    assert httpx.delete(f"{base_url}/suppliers/{sup3_id}", headers=_auth(t_admin), timeout=5.0).status_code == 200

    # 5. Kepemilikan produk oleh supplier: supplier1 bisa ubah produk 1, ditolak 403 saat ubah produk 3 milik supplier2
    r_own = httpx.put(
        f"{base_url}/products/1",
        headers=_auth(t_sup1),
        json={
            "sku": "ALAT-001",
            "name": "Multimeter Digital",
            "category": "Alat ukur",
            "price": 280000,
            "stock": 5,
            "is_active": True,
        },
        timeout=5.0,
    )
    assert r_own.status_code == 200
    assert r_own.json()["price"] == 280000

    r_other = httpx.put(
        f"{base_url}/products/3",
        headers=_auth(t_sup1),
        json={
            "sku": "DAYA-001",
            "name": "Power Supply DC 30V 5A",
            "category": "Catu daya",
            "price": 1000,
            "stock": 99,
            "is_active": True,
        },
        timeout=5.0,
    )
    assert r_other.status_code == 403

    # Supplier menambah produk baru (201) & SKU duplikat (409)
    r_prod = httpx.post(
        f"{base_url}/products",
        headers=_auth(t_sup2),
        json={
            "sku": "OSC-001",
            "name": "Osiloskop Mini",
            "category": "Alat ukur",
            "price": 500000,
            "stock": 4,
        },
        timeout=5.0,
    )
    assert r_prod.status_code == 201
    new_prod_id = r_prod.json()["id"]

    r_dup_sku = httpx.post(
        f"{base_url}/products",
        headers=_auth(t_sup2),
        json={
            "sku": "OSC-001",
            "name": "Duplikat",
            "category": "Alat ukur",
            "price": 100000,
            "stock": 1,
        },
        timeout=5.0,
    )
    assert r_dup_sku.status_code == 409

    # 6. Buyer1 membuat order sukses (201), server menghitung total dan mengurangi stok
    r_order = httpx.post(
        f"{base_url}/orders",
        headers=_auth(t_buy1),
        json={"items": [{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 1}]},
        timeout=5.0,
    )
    assert r_order.status_code == 201
    order_data = r_order.json()
    assert order_data["total_amount"] == 280000 * 2 + 35000 * 1
    order_id = order_data["id"]

    # Pastikan stok produk 1 berkurang dari 5 menjadi 3
    p1_after = httpx.get(f"{base_url}/products/1", headers=_auth(t_buy1), timeout=5.0).json()
    assert p1_after["stock"] == 3

    # 7. Order dengan satu item stok tidak cukup harus gagal 409 dan stok produk lain tidak berkurang
    r_fail_stock = httpx.post(
        f"{base_url}/orders",
        headers=_auth(t_buy1),
        json={"items": [{"product_id": 2, "quantity": 1}, {"product_id": 1, "quantity": 99}]},
        timeout=5.0,
    )
    assert r_fail_stock.status_code == 409
    p2_after_fail = httpx.get(f"{base_url}/products/2", headers=_auth(t_buy1), timeout=5.0).json()
    assert p2_after_fail["stock"] == 11  # Tetap 11, tidak berubah!

    # 8. Produk yang sudah ada di order tidak boleh dihapus permanen (409)
    assert httpx.delete(f"{base_url}/products/1", headers=_auth(t_sup1), timeout=5.0).status_code == 409
    # Produk baru tanpa order boleh dihapus (200)
    assert httpx.delete(f"{base_url}/products/{new_prod_id}", headers=_auth(t_sup2), timeout=5.0).status_code == 200

    # 9. Isolasi order: buyer2 tidak bisa lihat order buyer1 (403); admin bisa lihat semua (200)
    assert httpx.get(f"{base_url}/orders/{order_id}", headers=_auth(t_buy2), timeout=5.0).status_code == 403
    assert httpx.get(f"{base_url}/orders/{order_id}", headers=_auth(t_buy1), timeout=5.0).status_code == 200
    assert httpx.get(f"{base_url}/orders/{order_id}", headers=_auth(t_admin), timeout=5.0).status_code == 200


@pytest.fixture()
def monolith_server(tmp_path: Path):
    port = 18000
    env = os.environ.copy()
    env.update(
        {
            "SECRET_KEY": "test_secret_key_monolith_elektromart_32bytes",
            "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
            "MONOLITH_DATABASE_URL": f"sqlite:///{(tmp_path / 'monolith.db').as_posix()}",
        }
    )
    proc = _spawn_uvicorn(ROOT_DIR / "monolith", port, env)
    try:
        _wait_ready(f"http://127.0.0.1:{port}/health")
        yield f"http://127.0.0.1:{port}"
    finally:
        _kill_process_tree(proc)


@pytest.fixture()
def microservices_cluster(tmp_path: Path):
    env = os.environ.copy()
    env.update(
        {
            "SECRET_KEY": "test_secret_key_microservices_elektromart_32b",
            "INTERNAL_API_KEY": "test_internal_key_elektromart_123",
            "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
            "IDENTITY_DATABASE_URL": f"sqlite:///{(tmp_path / 'identity.db').as_posix()}",
            "CATALOG_DATABASE_URL": f"sqlite:///{(tmp_path / 'catalog.db').as_posix()}",
            "ORDER_DATABASE_URL": f"sqlite:///{(tmp_path / 'orders.db').as_posix()}",
            "IDENTITY_SERVICE_URL": "http://127.0.0.1:18001",
            "CATALOG_SERVICE_URL": "http://127.0.0.1:18002",
            "ORDER_SERVICE_URL": "http://127.0.0.1:18003",
            "HTTP_TIMEOUT_SECONDS": "5.0",
        }
    )
    procs = {
        "identity": _spawn_uvicorn(ROOT_DIR / "microservices" / "identity_service", 18001, env),
        "catalog": _spawn_uvicorn(ROOT_DIR / "microservices" / "catalog_service", 18002, env),
        "order": _spawn_uvicorn(ROOT_DIR / "microservices" / "order_service", 18003, env),
        "gateway": _spawn_uvicorn(ROOT_DIR / "microservices" / "gateway", 18080, env),
    }
    try:
        _wait_ready("http://127.0.0.1:18001/health")
        _wait_ready("http://127.0.0.1:18002/health")
        _wait_ready("http://127.0.0.1:18003/health")
        _wait_ready("http://127.0.0.1:18080/")
        yield {"gateway": "http://127.0.0.1:18080", "procs": procs}
    finally:
        for proc in procs.values():
            _kill_process_tree(proc)


def test_monolith_elektromart(monolith_server: str) -> None:
    _run_shared_contract_suite(monolith_server)


def test_microservices_elektromart_saga_and_fault_isolation(microservices_cluster: dict) -> None:
    gw = microservices_cluster["gateway"]
    procs = microservices_cluster["procs"]

    # 1. Jalankan suite kontrak yang sama persis melalui API Gateway
    _run_shared_contract_suite(gw)

    # 2. Uji Gateway Health Check paralel
    health = httpx.get(f"{gw}/gateway/health", timeout=5.0)
    assert health.status_code == 200
    assert health.json()["overall_status"] == "healthy"
    assert len(health.json()["services"]) == 3

    # 3. Uji Gateway API Composition (Order Detail Aggregation)
    t_buy1 = _login(gw, "buyer1", "Buyer1!2026")
    detail = httpx.get(f"{gw}/gateway/orders/1/detail", headers=_auth(t_buy1), timeout=5.0)
    assert detail.status_code == 200
    detail_json = detail.json()
    assert detail_json["buyer"]["username"] == "buyer1"
    assert detail_json["items"][0]["sku"] == "ALAT-001"

    # 4. Uji Saga Compensating Rollback: X-Simulate-Failure=true harus mengembalikan stok!
    stock_before = httpx.get(f"{gw}/products/1", headers=_auth(t_buy1), timeout=5.0).json()["stock"]
    r_saga_fail = httpx.post(
        f"{gw}/orders",
        headers={**_auth(t_buy1), "X-Simulate-Failure": "true"},
        json={"items": [{"product_id": 1, "quantity": 2}]},
        timeout=5.0,
    )
    assert r_saga_fail.status_code == 500
    assert "kompensasi Saga" in r_saga_fail.json()["detail"]
    stock_after = httpx.get(f"{gw}/products/1", headers=_auth(t_buy1), timeout=5.0).json()["stock"]
    assert stock_after == stock_before

    # 5. Uji Fault Isolation: matikan Catalog Service -> /auth/me & /orders GET tetap jalan, checkout 503
    _kill_process_tree(procs["catalog"])

    degraded_health = httpx.get(f"{gw}/gateway/health", timeout=10.0).json()
    assert degraded_health["overall_status"] == "degraded"
    assert httpx.get(f"{gw}/auth/me", headers=_auth(t_buy1), timeout=10.0).status_code == 200
    assert httpx.get(f"{gw}/orders/1", headers=_auth(t_buy1), timeout=10.0).status_code == 200

    # Checkout ke Order Service saat Catalog Service mati harus mengembalikan 503 Service Unavailable
    r_checkout_down = httpx.post(
        f"{gw}/orders",
        headers=_auth(t_buy1),
        json={"items": [{"product_id": 1, "quantity": 1}]},
        timeout=10.0,
    )
    assert r_checkout_down.status_code == 503

    # Gateway Aggregation tetap berjalan dengan graceful degradation saat Catalog mati
    degraded_detail = httpx.get(f"{gw}/gateway/orders/1/detail", headers=_auth(t_buy1), timeout=10.0)
    assert degraded_detail.status_code == 200
    assert degraded_detail.json()["items"][0]["catalog_status"] == "unavailable (degraded)"
