import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Enum, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from db.session import Base


class TicketStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class TicketCategory(str, enum.Enum):
    API_ERROR = "接口错误"
    SERVICE_DOWN = "服务不可用"
    DEPLOY_FAIL = "发布失败"
    PERMISSION_ISSUE = "权限问题"
    CONFIG_ISSUE = "配置问题"
    PERFORMANCE_ISSUE = "性能问题"
    CONSULTATION = "使用咨询"
    UNKNOWN = "无法判断"


class Environment(str, enum.Enum):
    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    system = Column(String(100), nullable=False)
    environment = Column(Enum(Environment), nullable=False)
    category = Column(Enum(TicketCategory), nullable=False, default=TicketCategory.UNKNOWN)
    priority = Column(Enum(TicketPriority), nullable=False, default=TicketPriority.P3)
    status = Column(Enum(TicketStatus), nullable=False, default=TicketStatus.OPEN)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    tried_steps = Column(Text, nullable=True)
    error_log = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    messages = relationship("Message", back_populates="ticket", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="ticket", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="ticket", cascade="all, delete-orphan")
    audit_events = relationship("AuditEvent", back_populates="ticket", cascade="all, delete-orphan")
