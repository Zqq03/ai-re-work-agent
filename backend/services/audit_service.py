from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import AuditEvent, ActorType, AuditEventType


class AuditService:
    """审计日志服务"""

    async def log_audit(
        self,
        db: AsyncSession,
        actor_type: ActorType,
        event_type: AuditEventType,
        details: str,
        ticket_id: Optional[int] = None,
        actor_id: Optional[int] = None,
        ip_address: Optional[str] = None
    ) -> AuditEvent:
        """记录审计事件"""
        event = AuditEvent(
            ticket_id=ticket_id,
            actor_type=actor_type,
            actor_id=actor_id,
            event_type=event_type,
            details=details,
            ip_address=ip_address
        )
        db.add(event)
        await db.flush()
        return event

    async def get_ticket_audit_logs(
        self,
        db: AsyncSession,
        ticket_id: int,
        page: int = 1,
        page_size: int = 50
    ):
        """获取工单的审计日志"""
        offset = (page - 1) * page_size

        count_result = await db.execute(
            select(AuditEvent).where(AuditEvent.ticket_id == ticket_id)
        )
        total = len(count_result.scalars().all())

        result = await db.execute(
            select(AuditEvent)
            .where(AuditEvent.ticket_id == ticket_id)
            .order_by(AuditEvent.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = result.scalars().all()

        return {
            "total": total,
            "items": items,
            "page": page,
            "page_size": page_size
        }

    async def get_all_audit_logs(
        self,
        db: AsyncSession,
        event_type: Optional[AuditEventType] = None,
        page: int = 1,
        page_size: int = 50
    ):
        """获取全量审计日志（管理员）"""
        offset = (page - 1) * page_size

        query = select(AuditEvent)
        if event_type:
            query = query.where(AuditEvent.event_type == event_type)

        count_result = await db.execute(query)
        total = len(count_result.scalars().all())

        query = query.order_by(AuditEvent.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        items = result.scalars().all()

        return {
            "total": total,
            "items": items,
            "page": page,
            "page_size": page_size
        }


audit_service = AuditService()
