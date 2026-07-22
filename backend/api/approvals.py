from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from db.session import get_db
from core.security import get_current_user, require_oncall
from models.user import User
from schemas.agent import ApprovalResponse, ApprovalAction
from services.approval_service import approval_service
from agent_engine.agent_engine import AgentEngine

router = APIRouter(prefix="/tickets/{ticket_id}/approvals", tags=["审批"])


@router.get("", response_model=List[ApprovalResponse])
async def get_ticket_approvals(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取工单的审批列表"""
    return await approval_service.get_ticket_approvals(db, ticket_id, current_user)


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_action(
    ticket_id: int,
    approval_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_oncall)
):
    """批准操作"""
    approval = await approval_service.approve(db, ticket_id, approval_id, current_user)

    # 批准后自动执行操作
    engine = AgentEngine(db)
    await engine.execute_approved_action(ticket_id, approval_id)

    return approval


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject_action(
    ticket_id: int,
    approval_id: int,
    action_data: ApprovalAction,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_oncall)
):
    """拒绝操作"""
    return await approval_service.reject(
        db, ticket_id, approval_id, current_user, action_data.reject_reason or ""
    )
