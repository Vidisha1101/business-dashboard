from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String, nullable=False, index=True)
    stock = Column(Integer, default=0)
    date = Column(String, nullable=True)
    current_stock = Column(Integer, default=0)
    purchase_price = Column(Float, default=0.0)
    sales = relationship("Sale", back_populates="product")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(String, nullable=False)
    customer_name = Column(String, nullable=False)
    product_name = Column(String, nullable=False, index=True)
    qty_sold = Column(Integer, default=0)
    selling_price = Column(Float, default=0.0)
    amount_received = Column(Float, default=0.0)
    payment_status = Column(String, default="Pending")
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    product = relationship("Product", back_populates="sales")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, nullable=True)
    customer_name = Column(String, nullable=False)
    product_name = Column(String, nullable=False)
    amount_received = Column(Float, default=0.0)
    payment_status = Column(String, default="Pending")
