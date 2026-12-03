"""ORM mapping. schema.sql is the source of truth; tests verify the two stay in step."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String,
                        UniqueConstraint, func)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def pk() -> Mapped[int]:
    return mapped_column(Integer, primary_key=True)


def fk(target: str, ondelete: str | None = None) -> Mapped[int]:
    return mapped_column(ForeignKey(target, ondelete=ondelete), nullable=False)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Supplier(Base):
    __tablename__ = "suppliers"
    supplier_id: Mapped[int] = pk()
    supplier_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    created_at: Mapped[datetime] = created()
    products: Mapped[list["SupplierProduct"]] = relationship(back_populates="supplier")


class Warehouse(Base):
    __tablename__ = "warehouses"
    __table_args__ = (CheckConstraint("capacity > 0"),)
    warehouse_id: Mapped[int] = pk()
    warehouse_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = created()


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("unit_price > 0"),)
    product_id: Mapped[int] = pk()
    product_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = created()


class Customer(Base):
    __tablename__ = "customers"
    customer_id: Mapped[int] = pk()
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    region: Mapped[str] = mapped_column(String(60), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    created_at: Mapped[datetime] = created()


class SupplierProduct(Base):
    __tablename__ = "supplier_products"
    __table_args__ = (UniqueConstraint("supplier_id", "product_id"),
                      CheckConstraint("unit_cost > 0"), CheckConstraint("lead_time_days > 0"))
    supplier_product_id: Mapped[int] = pk()
    supplier_id: Mapped[int] = fk("suppliers.supplier_id", "CASCADE")
    product_id: Mapped[int] = fk("products.product_id", "CASCADE")
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(nullable=False)
    supplier: Mapped[Supplier] = relationship(back_populates="products")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (UniqueConstraint("product_id", "warehouse_id", name="uq_inventory_product_warehouse"),
                      CheckConstraint("quantity >= 0"), CheckConstraint("reorder_level > 0"))
    inventory_id: Mapped[int] = pk()
    product_id: Mapped[int] = fk("products.product_id")
    warehouse_id: Mapped[int] = fk("warehouses.warehouse_id")
    quantity: Mapped[int] = mapped_column(nullable=False)
    reorder_level: Mapped[int] = mapped_column(nullable=False)
    last_updated: Mapped[datetime] = created()


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    po_id: Mapped[int] = pk()
    supplier_id: Mapped[int] = fk("suppliers.supplier_id")
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_date: Mapped[date] = mapped_column(Date, nullable=False)
    received_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    items: Mapped[list["PurchaseOrderItem"]] = relationship(cascade="all, delete-orphan")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (UniqueConstraint("po_id", "product_id"),
                      CheckConstraint("quantity > 0"), CheckConstraint("unit_cost > 0"))
    po_item_id: Mapped[int] = pk()
    po_id: Mapped[int] = fk("purchase_orders.po_id", "CASCADE")
    product_id: Mapped[int] = fk("products.product_id")
    quantity: Mapped[int] = mapped_column(nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class Order(Base):
    __tablename__ = "orders"
    order_id: Mapped[int] = pk()
    customer_id: Mapped[int] = fk("customers.customer_id")
    warehouse_id: Mapped[int] = fk("warehouses.warehouse_id")
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")
    shipments: Mapped[list["Shipment"]] = relationship(cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (UniqueConstraint("order_id", "product_id"),
                      CheckConstraint("quantity > 0"), CheckConstraint("unit_price > 0"))
    order_item_id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("orders.order_id", "CASCADE")
    product_id: Mapped[int] = fk("products.product_id")
    quantity: Mapped[int] = mapped_column(nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class Shipment(Base):
    __tablename__ = "shipments"
    shipment_id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("orders.order_id", "CASCADE")
    shipped_date: Mapped[date | None] = mapped_column(Date)
    expected_delivery: Mapped[date] = mapped_column(Date, nullable=False)
    actual_delivery: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False)


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    movement_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    inventory_id: Mapped[int] = fk("inventory.inventory_id", "CASCADE")
    old_quantity: Mapped[int] = mapped_column(nullable=False)
    new_quantity: Mapped[int] = mapped_column(nullable=False)
    reason: Mapped[str | None] = mapped_column(String(200))
    changed_at: Mapped[datetime] = created()
