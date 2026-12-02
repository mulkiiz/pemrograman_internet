"""Membuat akun dan katalog awal ElektroMart untuk praktikum lokal."""

from sqlmodel import Session, select

import crud
from models import Product, Supplier
from security import hash_password

DEMO_USERS = [
    ("admin", "AdminMart!2026", "admin"),
    ("supplier1", "Supplier1!2026", "supplier"),
    ("supplier2", "Supplier2!2026", "supplier"),
    ("buyer1", "Buyer1!2026", "buyer"),
    ("buyer2", "Buyer2!2026", "buyer"),
]


def seed_demo_data(session: Session) -> None:
    """Isi akun demo, profil supplier, dan katalog produk awal satu kali."""
    for username, password, role in DEMO_USERS:
        if crud.get_user_by_username(session, username) is None:
            crud.create_user(session, username, hash_password(password), role)

    if session.exec(select(Supplier)).first() is None:
        u1 = crud.get_user_by_username(session, "supplier1")
        u2 = crud.get_user_by_username(session, "supplier2")
        suppliers_to_add: list[Supplier] = []
        if u1 is not None and u1.id is not None:
            suppliers_to_add.append(
                Supplier(
                    user_id=u1.id,
                    name="CV Komponen Nusantara",
                    contact="0812-1000-0001",
                )
            )
        if u2 is not None and u2.id is not None:
            suppliers_to_add.append(
                Supplier(
                    user_id=u2.id,
                    name="PT Instrumen Presisi",
                    contact="0812-2000-0002",
                )
            )
        if suppliers_to_add:
            session.add_all(suppliers_to_add)
            session.commit()

    if session.exec(select(Product)).first() is None:
        u1 = crud.get_user_by_username(session, "supplier1")
        u2 = crud.get_user_by_username(session, "supplier2")
        s1 = crud.get_supplier_by_user_id(session, u1.id) if u1 and u1.id else None
        s2 = crud.get_supplier_by_user_id(session, u2.id) if u2 and u2.id else None
        products: list[Product] = []
        if s1 is not None and s1.id is not None:
            products.extend(
                [
                    Product(
                        supplier_id=s1.id,
                        sku="ALAT-001",
                        name="Multimeter Digital",
                        category="Alat ukur",
                        price=275000,
                        stock=5,
                    ),
                    Product(
                        supplier_id=s1.id,
                        sku="KOMP-001",
                        name="Breadboard 830 Titik",
                        category="Komponen",
                        price=35000,
                        stock=12,
                    ),
                ]
            )
        if s2 is not None and s2.id is not None:
            products.append(
                Product(
                    supplier_id=s2.id,
                    sku="DAYA-001",
                    name="Power Supply DC 30V 5A",
                    category="Catu daya",
                    price=650000,
                    stock=3,
                )
            )
        if products:
            session.add_all(products)
            session.commit()
