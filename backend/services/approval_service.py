from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Approval, ApprovalStatus, Ticket, User, UserRole,
    AuditEventType, ActorType
)
from core.exceptions import BusinessException
from services.audit_service import audit_service


class ApprovalService:
    """审批服务（幂等控制核心）"""

    async def get_ticket_approvals(
        self,
        db: AsyncSession,
        ticket_id: int,
        current_user: User
    ):
        """获取工单的审批列表"""
        from services.ticket_service import ticket_service
        await ticket_service.get_ticket_detail(db, ticket_id, current_user)

        result = await db.execute(
            select(Approval)
            .where(Approval.ticket_id == ticket_id)
            .order_by(Approval.created_at.desc())
        )
        return result.scalars().all()

    async def approve(
        self,
        db: AsyncSession,
        ticket_id: int,
        approval_id: int,
        current_user: User
    ) -> Approval:
        """批准操作（带并发控制）"""
        # 权限校验：高风险操作需要值班工程师以上
        from services.ticket_service import ticket_service
        ticket = await ticket_service.get_ticket_detail(db, ticket_id, current_user)

        if current_user.role == UserRole.DEVELOPER:
            # 普通用户只能批准低风险测试环境操作
            # 这里简化处理：普通开发一律不允许批准副作用操作
            raise BusinessException(403, "无权批准该操作，请联系值班工程师")

        # 行锁查询，防止并发
        result = await db.execute(
            select(Approval)
            .where(Approval.id == approval_id)
            .with_for_update()
        )
        approval = result.scalar_one_or_none()

        if not approval or approval.ticket_id != ticket_id:
            raise BusinessException(404, "审批记录不存在")

        # 状态校验
        if approval.status != ApprovalStatus.PENDING:
            raise BusinessException(400, f"审批当前状态为{approval.status.value}，无法批准")

        # 过期校验
        if approval.expires_at < datetime.utcnow():
            approval.status = ApprovalStatus.EXPIRED
            await db.commit()
            raise BusinessException(400, "审批已过期")

        # 批准
        approval.status = ApprovalStatus.APPROVED
        approval.approved_by = current_user.id

        await audit_service.log_audit(
            db=db,
            actor_type=ActorType.USER,
            actor_id=current_user.id,
            event_type=AuditEventType.APPROVAL_GRANTED,
            details=f"批准操作: {approval.action_type}",
            ticket_id=ticket_id
        )

        await db.commit()
        await db.refresh(approval)
        return approval

    async def reject(
        self,
        db: AsyncSession,
        ticket_id: int,
        approval_id: int,
        current_user: User,
        reject_reason: str = ""
    ) -> Approval:
        """拒绝操作"""
        from services.ticket_service import ticket_service
        ticket = await ticket_service.get_ticket_detail(db, ticket_id, current_user)

        if current_user.role == UserRole.DEVELOPER:
            raise BusinessException(403, "无权拒绝该操作")

        result = await db.execute(
            select(Approval)
            .where(Approval.id == approval_id)
            .with_for_update()
        )
        approval = result.scalar_one_or_none()

        if not approval or approval.ticket_id != ticket_id:
            raise BusinessException(404, "审批记录不存在")

        if approval.status != ApprovalStatus.PENDING:
            raise BusinessException(400, f"审批当前状态为{approval.status.value}，无法拒绝")

        approval.status = ApprovalStatus.REJECTED
        approval.reject_reason = reject_reason

        await audit_service.log_audit(
            db=db,
            actor_type=ActorType.USER,
            actor_id=current_user.id,
            event_type=AuditEventType.APPROVAL_REJECTED,
            details=f"拒绝操作: {approval.action_type}, 原因: {reject_reason}",
            ticket_id=ticket_id
        )

        await db.commit()
        await db.refresh(approval)
        return approval


approval_service = ApprovalService()
