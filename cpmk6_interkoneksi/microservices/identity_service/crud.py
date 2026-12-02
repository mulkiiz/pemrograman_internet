"""Operasi database Identity Service."""

from sqlmodel import Session, select

from models import Supplier, User
from schemas import SupplierCreate, SupplierUpdate


def get_user(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def get_user_by_username(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(User.username == username)).first()


def get_users(session: Session) -> list[User]:
    return list(session.exec(select(User).order_by(User.id)).all())


def create_user(
    session: Session, username: str, password_hash: str, role: str
) -> User:
    user = User(username=username, password_hash=password_hash, role=role)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_suppliers(session: Session) -> list[Supplier]:
    return list(session.exec(select(Supplier).order_by(Supplier.id)).all())


def get_supplier(session: Session, supplier_id: int) -> Supplier | None:
    return session.get(Supplier, supplier_id)


def get_supplier_by_user_id(session: Session, user_id: int) -> Supplier | None:
    return session.exec(select(Supplier).where(Supplier.user_id == user_id)).first()


def create_supplier(session: Session, data: SupplierCreate) -> Supplier:
    supplier = Supplier(**data.model_dump())
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def update_supplier(
    session: Session, supplier: Supplier, data: SupplierUpdate
) -> Supplier:
    for key, value in data.model_dump().items():
        setattr(supplier, key, value)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def delete_supplier(session: Session, supplier: Supplier) -> None:
    session.delete(supplier)
    session.commit()
