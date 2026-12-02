"""Seed katalog produk awal pada Catalog Service."""

from sqlmodel import Session, select

from models import Product


def seed_demo_data(session: Session) -> None:
    if session.exec(select(Product)).first() is not None:
        return

    session.add_all(
        [
            Product(
                supplier_id=1,  # Merujuk profil supplier1 di Identity Service
                sku="ALAT-001",
                name="Multimeter Digital",
                category="Alat ukur",
                price=275000,
                stock=5,
            ),
            Product(
                supplier_id=1,
                sku="KOMP-001",
                name="Breadboard 830 Titik",
                category="Komponen",
                price=35000,
                stock=12,
            ),
            Product(
                supplier_id=2,  # Merujuk profil supplier2 di Identity Service
                sku="DAYA-001",
                name="Power Supply DC 30V 5A",
                category="Catu daya",
                price=650000,
                stock=3,
            ),
        ]
    )
    session.commit()
