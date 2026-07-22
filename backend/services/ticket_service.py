from typing import Optional, List
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Ticket, TicketStatus, TicketPriority, TicketCategory,
    Environment, User, UserRole, Message, SenderType, AuditEventType, ActorType
)
from schemas.ticket import TicketCreate, TicketUpdate
from core.exceptions import BusinessException
from services.audit_service import audit_service


class TicketService:
    """工单服务"""

    async def create_ticket(
        self,
        db: AsyncSession,
        ticket_data: TicketCreate,
        creator_id: int
    ) -> Ticket:
        """创建工单"""
        ticket = Ticket(
            title=ticket_data.title,
            description=ticket_data.description,
            system=ticket_data.system,
            environment=ticket_data.environment,
            tried_steps=ticket_data.tried_steps,
            error_log=ticket_data.error_log,
            creator_id=creator_id
        )
        db.add(ticket)
        await db.flush()

        # 记录审计
        await audit_service.log_audit(
            db=db,
            actor_type=ActorType.USER,
            actor_id=creator_id,
            event_type=AuditEventType.TICKET_CREATED,
            details=f"创建工单: {ticket.title}",
            ticket_id=ticket.id
        )

        await db.commit()
        await db.refresh(ticket)
        return ticket

    async def get_ticket_list(
        self,
        db: AsyncSession,
        current_user: User,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        category: Optional[TicketCategory] = None,
        system: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ):
        """获取工单列表（带权限过滤）"""
        offset = (page - 1) * page_size

        query = select(Ticket)

        # 普通开发只能看自己的工单
        if current_user.role == UserRole.DEVELOPER:
            query = query.where(Ticket.creator_id == current_user.id)

        # 筛选条件
        if status:
            query = query.where(Ticket.status == status)
        if priority:
            query = query.where(Ticket.priority == priority)
        if category:
            query = query.where(Ticket.category == category)
        if system:
            query = query.where(Ticket.system.like(f"%{system}%"))

        # 总数
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # 分页查询
        query = query.order_by(Ticket.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        items = result.scalars().all()

        return {
            "total": total,
            "items": items,
            "page": page,
            "page_size": page_size
        }

    async def get_ticket_detail(
        self,
        db: AsyncSession,
        ticket_id: int,
        current_user: User
    ) -> Ticket:
        """获取工单详情（带权限校验）"""
        ticket = await db.get(Ticket, ticket_id)
        if not ticket:
            raise BusinessException(404, "工单不存在")

        # 权限校验：普通用户只能看自己的
        if current_user.role == UserRole.DEVELOPER and ticket.creator_id != current_user.id:
            raise BusinessException(403, "无权查看他人工单")

        return ticket

    async def update_ticket(
        self,
        db: AsyncSession,
        ticket_id: int,
        update_data: TicketUpdate,
        current_user: User
    ) -> Ticket:
        """更新工单"""
        ticket = await self.get_ticket_detail(db, ticket_id, current_user)

        # 权限校验：修改优先级/状态需要值班工程师以上权限
        if update_data.priority and current_user.role == UserRole.DEVELOPER:
            raise BusinessException(403, "无权修改工单优先级")

        if update_data.status and current_user.role == UserRole.DEVELOPER:
            raise BusinessException(403, "无权修改工单状态")

        update_dict = update_data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(ticket, field, value)

        await db.flush()

        # 记录审计
        if update_data.status:
            await audit_service.log_audit(
                db=db,
                actor_type=ActorType.USER,
                actor_id=current_user.id,
                event_type=AuditEventType.TICKET_STATUS_CHANGED,
                details=f"工单状态变更为: {update_data.status.value}",
                ticket_id=ticket_id
            )

        if update_data.priority:
            await audit_service.log_audit(
                db=db,
                actor_type=ActorType.USER,
                actor_id=current_user.id,
                event_type=AuditEventType.TICKET_PRIORITY_CHANGED,
                details=f"工单优先级变更为: {update_data.priority.value}",
                ticket_id=ticket_id
            )

        await db.commit()
        await db.refresh(ticket)
        return ticket

    async def add_message(
        self,
        db: AsyncSession,
        ticket_id: int,
        content: str,
        current_user: User
    ) -> Message:
        """添加消息"""
        ticket = await self.get_ticket_detail(db, ticket_id, current_user)

        message = Message(
            ticket_id=ticket_id,
            sender_type=SenderType.USER,
            content=content
        )
        db.add(message)
        await db.commit()
        await db.refresh(message)
        return message

    async def get_ticket_messages(
        self,
        db: AsyncSession,
        ticket_id: int,
        current_user: User
    ) -> List[Message]:
        """获取工单所有消息"""
        await self.get_ticket_detail(db, ticket_id, current_user)

        result = await db.execute(
            select(Message)
            .where(Message.ticket_id == ticket_id)
            .order_by(Message.created_at.asc())
        )
        return result.scalars().all()


ticket_service = TicketService()
