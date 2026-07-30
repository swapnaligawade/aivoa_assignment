from datetime import datetime
from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    complaint_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    customer_name: Mapped[str] = mapped_column(String(200), default="")
    complaint_source: Mapped[str] = mapped_column(String(60), default="")
    product_name: Mapped[str] = mapped_column(String(200), default="")
    product_strength_grade: Mapped[str] = mapped_column(String(100), default="")
    batch_lot_number: Mapped[str] = mapped_column(String(100), default="")
    manufacturing_date: Mapped[str] = mapped_column(String(40), default="")
    expiry_date: Mapped[str] = mapped_column(String(40), default="")
    quantity_affected: Mapped[str] = mapped_column(String(80), default="")
    complaint_type: Mapped[str] = mapped_column(String(80), default="")
    complaint_date: Mapped[str] = mapped_column(String(40), default="")
    priority: Mapped[str] = mapped_column(String(30), default="Medium")
    initial_severity: Mapped[str] = mapped_column(String(30), default="Medium")
    description: Mapped[str] = mapped_column(Text, default="")
    raw_source: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
