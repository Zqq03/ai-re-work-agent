from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from models.ticket import TicketStatus, TicketPriority, TicketCategory, Environment


class TicketCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=10)
    system: str = Field(..., max_length=100)
    environment: Environment
    tried_steps: Optional[str] = None
    error_log: Optional[str] = None


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[TicketCategory] = None
    priority: Optional[TicketPriority] = None
    status: Optional[TicketStatus] = None
    assignee_id: Optional[int] = None


class TicketResponse(BaseModel):
    id: int
    title: str
    description: str
    system: str
    environment: Environment
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    creator_id: int
    assignee_id: Optional[int] = None
    tried_steps: Optional[str] = None
    error_log: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TicketListResponse(BaseModel):
    total: int
    items: List[TicketResponse]
    page: int
    page_size: int


class MessageCreate(BaseModel):
    content: str


class MessageResponse(BaseModel):
    id: int
    ticket_id: int
    sender_type: str
    content: str
    message_type: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
