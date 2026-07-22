import enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Enum, DateTime, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from db.session import Base


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    USED = "used"


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    action_type = Column(String(100), nullable=False)
    action_payload_hash = Column(String(64), nullable=False)
    action_details = Column(Text, nullable=False)
    requested_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(Enum(ApprovalStatus), nullable=False, default=ApprovalStatus.PENDING)
    expires_at = Column(DateTime, nullable=False, default=lambda: datetime.utcnow() + timedelta(hours=24))
    used_at = Column(DateTime, nullable=True)
    reject_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint('action_payload_hash', name='uix_action_payload_hash'),
    )

    ticket = relationship("Ticket", back_populates="approvals")
