from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_db
from core.security import require_admin, require_oncall
from models import AuditEventType
from services.audit_service import audit_service

router = APIRouter(prefix="/audit", tags=["审计"])


@router.get("/tickets/{ticket_id}")
async def get_ticket_audit_log(
    ticket_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_oncall)
):
    """获取工单审计日志"""
    return await audit_service.get_ticket_audit_logs(db, ticket_id, page, page_size)


@router.get("")
async def get_all_audit_log(
    event_type: Optional[AuditEventType] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin)
):
    """获取全量审计日志（仅管理员）"""
    return await audit_service.get_all_audit_logs(db, event_type, page, page_size)
