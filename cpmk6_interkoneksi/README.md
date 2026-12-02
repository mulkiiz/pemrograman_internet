# Praktikum CPMK-6: Interkoneksi Layanan — Monolitik vs Microservis (ElektroMart)

Proyek lanjutan dari **CPMK-4** (FastAPI, SQLModel, SQLite CRUD) dan **CPMK-5** (JWT, hashing Argon2, RBAC). Pada praktikum **CPMK-6** ini, mahasiswa membangun dan membandingkan **dua arsitektur pemrograman internet secara langsung** untuk studi kasus marketplace perlengkapan praktikum **ElektroMart**:

1. **Bagian A — Arsitektur Monolitik (`monolith/`, Port `8000`)**: satu aplikasi FastAPI dan satu database SQLite (`elektromart_monolith.db`) dengan transaksi ACID tunggal.
2. **Bagian B — Arsitektur Microservis (`microservices/`, Port `8001`–`8003` + Gateway `8080`)**: tiga service domain terpisah dengan pola *Database-per-Service*, komunikasi HTTP asinkron (`httpx`), *Saga Compensating Transaction*, dan satu **API Gateway** dengan *parallel aggregation* (`asyncio.gather`).

> **Peringatan**: Akun latihan, secret `.env`, dan fitur simulasi error hanya untuk praktikum lokal. Jangan gunakan konfigurasi demo ini di lingkungan produksi atau jaringan publik.

## Struktur Folder

```text
cpmk6_interkoneksi/
|-- monolith/                              # Bagian A: 1 proses FastAPI + 1 SQLite DB (Port 8000)
|   |-- main.py
|   |-- config.py
|   |-- database.py
|   |-- models.py                          # User, Supplier, Product, Order, ItemOrder
|   |-- schemas.py
|   |-- crud.py                            # Transaksi checkout atomik database tunggal
|   |-- security.py
|   |-- seed.py
|   `-- routers/
|       |-- auth.py
|       |-- users.py
|       |-- suppliers.py
|       |-- products.py
|       `-- orders.py
|-- microservices/                         # Bagian B: 3 Microservice + 1 API Gateway
|   |-- identity_service/                  # Port 8001, DB: identity.db (User & Supplier)
|   |-- catalog_service/                   # Port 8002, DB: catalog.db (Product & Stock)
|   |-- order_service/                     # Port 8003, DB: orders.db (Order, ItemOrder, Saga)
|   `-- gateway/                           # Port 8080, Reverse Proxy & Parallel Aggregator
|-- scripts/
|   |-- start_monolith.ps1
|   |-- start_microservices.ps1
|   `-- stop_microservices.ps1
|-- tests/
|   `-- test_elektromart.py                # Pengujian integrasi end-to-end kedua arsitektur
|-- .env.example
|-- requirements.txt
|-- praktikum_cpmk6.postman_collection.json
|-- praktikum_cpmk6.postman_environment.json
|-- README.md
`-- Modul_Praktikum_CPMK6_Monolitik_dan_Microservis.pdf
```

## Persiapan Lingkungan (Windows PowerShell)

```powershell
cd C:\xampp\htdocs\pemrogramaninternet\cpmk6_interkoneksi
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Salin `.env.example` menjadi `.env`, lalu buat dua kunci acak untuk `SECRET_KEY` dan `INTERNAL_API_KEY`:

```powershell
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32)); print('INTERNAL_API_KEY=' + secrets.token_urlsafe(24))"
```

Tempel kedua nilai tersebut ke dalam file `.env`.

## Akun Demo ElektroMart

Semua akun berikut dibuat otomatis oleh `seed.py` (password disimpan sebagai hash Argon2):

| Username | Password | Role | Keterangan |
|---|---|---|---|
| `admin` | `AdminMart!2026` | `admin` | Kelola user, supplier, dan lihat semua order |
| `supplier1` | `Supplier1!2026` | `supplier` | Profil `CV Komponen Nusantara` (memiliki `ALAT-001`, `KOMP-001`) |
| `supplier2` | `Supplier2!2026` | `supplier` | Profil `PT Instrumen Presisi` (memiliki `DAYA-001`) |
| `buyer1` | `Buyer1!2026` | `buyer` | Pembeli 1 untuk uji checkout & isolasi order |
| `buyer2` | `Buyer2!2026` | `buyer` | Pembeli 2 untuk uji isolasi kepemilikan order |

## Menjalankan Bagian A: Arsitektur Monolitik (Port 8000)

```powershell
.\scripts\start_monolith.ps1
```

Atau secara manual:

```powershell
cd C:\xampp\htdocs\pemrogramaninternet\cpmk6_interkoneksi\monolith
..\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

Buka Swagger UI di `http://127.0.0.1:8000/docs`.

## Menjalankan Bagian B: Arsitektur Microservis (Port 8001, 8002, 8003, 8080)

Untuk menjalankan ke-4 proses sekaligus dengan skrip PowerShell:

```powershell
cd C:\xampp\htdocs\pemrogramaninternet\cpmk6_interkoneksi
.\scripts\start_microservices.ps1
```

Untuk menghentikan seluruh proses microservis:

```powershell
.\scripts\stop_microservices.ps1
```

Jika ingin melihat log tiap layanan secara terpisah, jalankan 4 terminal PowerShell terpisah:

1. **Identity Service (8001)**:
   `cd microservices\identity_service; ..\..\.venv\Scripts\python.exe -m uvicorn main:app --port 8001`
2. **Catalog Service (8002)**:
   `cd microservices\catalog_service; ..\..\.venv\Scripts\python.exe -m uvicorn main:app --port 8002`
3. **Order Service (8003)**:
   `cd microservices\order_service; ..\..\.venv\Scripts\python.exe -m uvicorn main:app --port 8003`
4. **API Gateway (8080)**:
   `cd microservices\gateway; ..\..\.venv\Scripts\python.exe -m uvicorn main:app --port 8080`

Buka Swagger UI terpadu melalui API Gateway di `http://127.0.0.1:8080/docs`.

## Daftar Endpoint Utama

Endpoint kontrak bisnis identik antara Monolitik (`:8000`) dan API Gateway (`:8080`):

| Metode & Path | Role | Layanan Tujuan (Microservis) |
|---|---|---|
| `POST /auth/token` | Publik | Identity Service (`8001`) |
| `GET /auth/me` | Semua role | Identity Service (`8001`) |
| `POST /users`, `GET /users` | `admin` | Identity Service (`8001`) |
| `POST /suppliers`, `GET /suppliers`, `GET/PUT/DELETE /suppliers/{id}` | `admin` | Identity Service (`8001`) + cek produk ke Catalog (`8002`) |
| `GET /products`, `GET /products/{id}` | Semua role (`buyer` hanya aktif) | Catalog Service (`8002`) |
| `GET /supplier/products`, `POST /products`, `PUT/DELETE /products/{id}` | `supplier` (milik sendiri) | Catalog Service (`8002`) + cek order ke Order (`8003`) |
| `POST /orders` | `buyer` | Order Service (`8003`) + reservasi stok ke Catalog (`8002`) |
| `GET /orders`, `GET /orders/{id}` | `admin` (semua), `buyer` (milik sendiri) | Order Service (`8003`) |
| `GET /gateway/health` | Publik (khusus Gateway) | Fan-out paralel ke 8001, 8002, 8003 |
| `GET /gateway/orders/{id}/detail` | `admin`, `buyer` (khusus Gateway) | Agregasi paralel Order + Identity + Catalog |

## Eksperimen Khusus Microservis

1. **Simulasi Saga Compensating Rollback**:
   Kirim `POST http://127.0.0.1:8080/orders` sebagai `buyer1` dengan header `X-Simulate-Failure: true`. Order Service akan mereservasi stok di Catalog Service lalu memicu error simulasi sebelum commit `orders.db`, kemudian memanggil `POST /internal/products/release` untuk mengembalikan stok di `catalog.db`.
2. **Isolasi Kegagalan (*Fault Isolation*)**:
   Matikan hanya proses `catalog_service` (Port `8002`), lalu akses `GET /gateway/health`, `GET /auth/me`, `GET /orders/1`, `POST /orders` (`503 Service Unavailable`), dan `GET /gateway/orders/1/detail` (*graceful degradation*).

## Pengujian Otomatis (`pytest`)

Pastikan tidak ada proses uji yang bentrok, lalu jalankan:

```powershell
cd C:\xampp\htdocs\pemrogramaninternet\cpmk6_interkoneksi
.\.venv\Scripts\python.exe -m pytest -v tests/test_elektromart.py
```
