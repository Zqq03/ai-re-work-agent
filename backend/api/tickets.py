from typing import Optional, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_db
from core.security import get_current_user, require_developer
from models.user import User
from models.ticket import TicketStatus, TicketPriority, TicketCategory
from schemas.ticket import (
    TicketCreate, TicketUpdate, TicketResponse,
    TicketListResponse, MessageCreate, MessageResponse
)
from services.ticket_service import ticket_service
from agent_engine.agent_engine import AgentEngine

router = APIRouter(prefix="/tickets", tags=["工单"])


@router.post("", response_model=TicketResponse)
async def create_ticket(
    ticket_data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """创建工单"""
    ticket = await ticket_service.create_ticket(db, ticket_data, current_user.id)

    # 自动启动Agent处理
    engine = AgentEngine(db)
    await engine.start_agent_run(ticket.id)

    return ticket


@router.get("", response_model=TicketListResponse)
async def get_ticket_list(
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    category: Optional[TicketCategory] = None,
    system: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取工单列表"""
    return await ticket_service.get_ticket_list(
        db, current_user, status, priority, category, system, page, page_size
    )


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket_detail(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取工单详情"""
    return await ticket_service.get_ticket_detail(db, ticket_id, current_user)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: int,
    update_data: TicketUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """更新工单"""
    return await ticket_service.update_ticket(db, ticket_id, update_data, current_user)


@router.get("/{ticket_id}/messages", response_model=List[MessageResponse])
async def get_ticket_messages(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取工单消息列表"""
    return await ticket_service.get_ticket_messages(db, ticket_id, current_user)


@router.post("/{ticket_id}/messages", response_model=MessageResponse)
async def send_message(
    ticket_id: int,
    msg_data: MessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """发送补充消息并触发Agent继续处理"""
    message = await ticket_service.add_message(db, ticket_id, msg_data.content, current_user)

    # 触发Agent继续处理
    engine = AgentEngine(db)
    await engine.continue_agent_run(ticket_id, msg_data.content)

    return message
