from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from db.session import get_db
from core.security import get_current_user, require_developer
from models.user import User
from models.agent_run import AgentRun
from schemas.agent import AgentRunResponse, ToolCallResponse
from services.ticket_service import ticket_service
from agent_engine.agent_engine import AgentEngine

router = APIRouter(prefix="/tickets/{ticket_id}/agent-runs", tags=["Agent运行"])


@router.post("", response_model=AgentRunResponse)
async def start_or_continue_agent_run(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """启动或继续Agent处理"""
    await ticket_service.get_ticket_detail(db, ticket_id, current_user)

    engine = AgentEngine(db)
    return await engine.continue_agent_run(ticket_id)


@router.get("", response_model=List[AgentRunResponse])
async def get_agent_runs(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取工单的所有Agent运行记录"""
    await ticket_service.get_ticket_detail(db, ticket_id, current_user)

    result = await db.execute(
        select(AgentRun)
        .where(AgentRun.ticket_id == ticket_id)
        .order_by(AgentRun.id.desc())
    )
    return result.scalars().all()


@router.get("/{run_id}", response_model=AgentRunResponse)
async def get_agent_run_detail(
    ticket_id: int,
    run_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取Agent运行详情"""
    await ticket_service.get_ticket_detail(db, ticket_id, current_user)

    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.ticket_id == ticket_id)
    )
    agent_run = result.scalar_one_or_none()
    if not agent_run:
        from core.exceptions import BusinessException
        raise BusinessException(404, "Agent运行记录不存在")
    return agent_run


@router.get("/{run_id}/tool-calls", response_model=List[ToolCallResponse])
async def get_agent_run_tool_calls(
    ticket_id: int,
    run_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_developer)
):
    """获取Agent运行的工具调用记录"""
    await ticket_service.get_ticket_detail(db, ticket_id, current_user)

    from models.tool_call import ToolCall
    result = await db.execute(
        select(ToolCall)
        .where(ToolCall.agent_run_id == run_id)
        .order_by(ToolCall.id.asc())
    )
    return result.scalars().all()
