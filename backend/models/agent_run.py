import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Enum, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from db.session import Base


class AgentStateEnum(str, enum.Enum):
    COLLECTING_INFORMATION = "COLLECTING_INFORMATION"
    INVESTIGATING = "INVESTIGATING"
    PROPOSING_PLAN = "PROPOSING_PLAN"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"
    FAILED = "FAILED"


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    state = Column(Enum(AgentStateEnum), nullable=False, default=AgentStateEnum.COLLECTING_INFORMATION)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    current_plan = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    ticket = relationship("Ticket", back_populates="agent_runs")
    tool_calls = relationship("ToolCall", back_populates="agent_run", cascade="all, delete-orphan")
