"""Seed akun demo dan profil supplier awal di Identity Service."""

from sqlmodel import Session, select

import crud
from models import Supplier
from security import hash_password

DEMO_USERS = [
    ("admin", "AdminMart!2026", "admin"),
    ("supplier1", "Supplier1!2026", "supplier"),
    ("supplier2", "Supplier2!2026", "supplier"),
    ("buyer1", "Buyer1!2026", "buyer"),
    ("buyer2", "Buyer2!2026", "buyer"),
]


def seed_demo_data(session: Session) -> None:
    for username, password, role in DEMO_USERS:
        if crud.get_user_by_username(session, username) is None:
            crud.create_user(session, username, hash_password(password), role)

    if session.exec(select(Supplier)).first() is None:
        u1 = crud.get_user_by_username(session, "supplier1")
        u2 = crud.get_user_by_username(session, "supplier2")
        suppliers: list[Supplier] = []
        if u1 is not None and u1.id is not None:
            suppliers.append(
                Supplier(
                    user_id=u1.id,
                    name="CV Komponen Nusantara",
                    contact="0812-1000-0001",
                )
            )
        if u2 is not None and u2.id is not None:
            suppliers.append(
                Supplier(
                    user_id=u2.id,
                    name="PT Instrumen Presisi",
                    contact="0812-2000-0002",
                )
            )
        if suppliers:
            session.add_all(suppliers)
            session.commit()
