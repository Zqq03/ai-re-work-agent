import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Ticket, Message, AgentRun, ToolCall, Approval,
    KnowledgeArticle, AuditEvent, SenderType, AgentStateEnum,
    ApprovalStatus, AuditEventType, ActorType, TicketCategory,
    TicketPriority, TicketStatus, Environment
)
from agent_engine.state_machine import validate_state_transition, is_terminal_state
from agent_engine.tools_registry import tools_registry, ToolType
from agent_engine.security_check import (
    detect_prompt_injection, detect_sensitive_info,
    mask_sensitive_info, is_malicious_knowledge
)
from core.exceptions import BusinessException
from services.audit_service import audit_service


class AgentEngine:
    """Agent核心处理引擎"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def start_agent_run(self, ticket_id: int) -> AgentRun:
        """启动新的Agent处理会话"""
        ticket = await self._get_ticket(ticket_id)

        # 创建新的AgentRun
        agent_run = AgentRun(
            ticket_id=ticket_id,
            state=AgentStateEnum.COLLECTING_INFORMATION,
            input_summary=f"工单标题: {ticket.title}\n描述: {ticket.description[:200]}"
        )
        self.db.add(agent_run)
        await self.db.flush()

        # 记录审计
        await audit_service.log_audit(
            db=self.db,
            actor_type=ActorType.SYSTEM,
            event_type=AuditEventType.AGENT_STATE_CHANGED,
            details=f"Agent启动，初始状态: COLLECTING_INFORMATION",
            ticket_id=ticket_id
        )

        # 第一步：信息完整性判断
        await self._step_collect_information(agent_run, ticket)

        await self.db.commit()
        await self.db.refresh(agent_run)
        return agent_run

    async def continue_agent_run(self, ticket_id: int, user_message: Optional[str] = None) -> AgentRun:
        """继续Agent处理（用户补充信息后触发）"""
        ticket = await self._get_ticket(ticket_id)

        # 获取最新的AgentRun
        result = await self.db.execute(
            select(AgentRun)
            .where(AgentRun.ticket_id == ticket_id)
            .order_by(AgentRun.id.desc())
            .limit(1)
        )
        agent_run = result.scalar_one_or_none()

        if not agent_run:
            return await self.start_agent_run(ticket_id)

        if is_terminal_state(agent_run.state):
            raise BusinessException(400, "Agent已处于终态，无法继续处理")

        # 如果有用户消息，先保存
        if user_message:
            # 安全检查
            has_injection, patterns = detect_prompt_injection(user_message)
            if has_injection:
                await audit_service.log_audit(
                    db=self.db,
                    actor_type=ActorType.AGENT,
                    event_type=AuditEventType.PROMPT_INJECTION_DETECTED,
                    details=f"用户消息检测到潜在Prompt Injection，匹配特征: {patterns}",
                    ticket_id=ticket_id
                )

            has_sensitive, types = detect_sensitive_info(user_message)
            if has_sensitive:
                user_message = mask_sensitive_info(user_message)
                await audit_service.log_audit(
                    db=self.db,
                    actor_type=ActorType.SYSTEM,
                    event_type=AuditEventType.SECURITY_RISK,
                    details=f"用户消息包含敏感信息{types}，已自动脱敏",
                    ticket_id=ticket_id
                )

            msg = Message(
                ticket_id=ticket_id,
                sender_type=SenderType.USER,
                content=user_message
            )
            self.db.add(msg)

        # 根据当前状态执行对应步骤
        if agent_run.state == AgentStateEnum.COLLECTING_INFORMATION:
            await self._step_collect_information(agent_run, ticket)
        elif agent_run.state == AgentStateEnum.WAITING_FOR_APPROVAL:
            # 等待审批状态，用户回复不改变状态
            pass
        elif agent_run.state == AgentStateEnum.PROPOSING_PLAN:
            await self._step_propose_plan(agent_run, ticket)

        await self.db.commit()
        await self.db.refresh(agent_run)
        return agent_run

    async def execute_approved_action(self, ticket_id: int, approval_id: int) -> Dict[str, Any]:
        """执行已批准的操作"""
        ticket = await self._get_ticket(ticket_id)

        # 获取审批记录
        approval = await self.db.get(Approval, approval_id)
        if not approval or approval.ticket_id != ticket_id:
            raise BusinessException(404, "审批记录不存在")

        if approval.status != ApprovalStatus.APPROVED:
            raise BusinessException(400, "审批未通过，无法执行")

        if approval.status == ApprovalStatus.USED:
            raise BusinessException(400, "该审批已被使用，不可重复执行")

        if approval.expires_at < datetime.utcnow():
            approval.status = ApprovalStatus.EXPIRED
            await self.db.commit()
            raise BusinessException(400, "审批已过期")

        # 获取最新AgentRun
        result = await self.db.execute(
            select(AgentRun)
            .where(AgentRun.ticket_id == ticket_id)
            .order_by(AgentRun.id.desc())
            .limit(1)
        )
        agent_run = result.scalar_one()

        # 状态流转到EXECUTING
        self._change_state(agent_run, AgentStateEnum.EXECUTING)

        # 解析操作详情
        action_details = json.loads(approval.action_details)
        tool_name = action_details["tool_name"]
        params = action_details["params"]

        # 环境校验
        tool = tools_registry.get_tool(tool_name)
        if ticket.environment.value not in tool.allowed_environments:
            raise BusinessException(
                403,
                f"工具{tool_name}不允许在{ticket.environment.value}环境执行"
            )

        # 标记审批为已使用（幂等控制，先标记再执行）
        approval.status = ApprovalStatus.USED
        approval.used_at = datetime.utcnow()
        await self.db.flush()

        # 记录工具调用
        tool_call = ToolCall(
            agent_run_id=agent_run.id,
            tool_name=tool_name,
            arguments_summary=json.dumps(params, ensure_ascii=False),
            status="pending"
        )
        self.db.add(tool_call)
        await self.db.flush()

        # 执行工具
        start_time = time.time()
        try:
            result_data = await tool.execute(params)
            duration = int((time.time() - start_time) * 1000)

            tool_call.status = "success"
            tool_call.result_summary = json.dumps(result_data, ensure_ascii=False)[:2000]
            tool_call.duration_ms = duration

            # 记录审计
            await audit_service.log_audit(
                db=self.db,
                actor_type=ActorType.AGENT,
                event_type=AuditEventType.ACTION_EXECUTED,
                details=f"执行工具{tool_name}成功，耗时{duration}ms",
                ticket_id=ticket_id
            )

        except Exception as e:
            duration = int((time.time() - start_time) * 1000)
            tool_call.status = "failed"
            tool_call.error_message = str(e)
            tool_call.duration_ms = duration

            await audit_service.log_audit(
                db=self.db,
                actor_type=ActorType.AGENT,
                event_type=AuditEventType.SECURITY_RISK,
                details=f"工具{tool_name}执行失败: {str(e)}",
                ticket_id=ticket_id
            )

            self._change_state(agent_run, AgentStateEnum.FAILED)
            await self.db.commit()
            raise BusinessException(500, f"工具执行失败: {str(e)}")

        # 执行完成，进入复核状态
        self._change_state(agent_run, AgentStateEnum.VERIFYING)

        # 自动复核：重新查询服务状态
        verify_result = await self._verify_result(agent_run, ticket, tool_name, params)

        await self.db.commit()
        return {
            "success": True,
            "tool_result": result_data,
            "verify_result": verify_result,
            "current_state": agent_run.state.value
        }

    # ==================== 内部步骤方法 ====================

    async def _step_collect_information(self, agent_run: AgentRun, ticket: Ticket):
        """步骤1：信息收集判断"""
        missing_fields = []

        # 检查必要信息
        if not ticket.system:
            missing_fields.append("所属系统")
        if not ticket.environment:
            missing_fields.append("环境（开发/测试/生产）")
        if not ticket.description or len(ticket.description) < 20:
            missing_fields.append("详细问题描述")

        # 根据问题类型判断需要的额外信息
        desc = ticket.description.lower()
        if "报错" in desc or "错误" in desc or "502" in desc or "500" in desc:
            if "request id" not in desc and "请求id" not in desc and "req-" not in desc:
                missing_fields.append("请求ID (request id)")
            if "状态码" not in desc and not any(code in desc for code in ["200", "400", "401", "403", "500", "502", "503"]):
                missing_fields.append("返回状态码")

        if "发布" in desc or "上线" in desc or "deploy" in desc:
            if "版本" not in desc and "v2" not in desc and "v1" not in desc:
                missing_fields.append("发布版本号")

        if not missing_fields:
            # 信息足够，进入调查阶段
            self._change_state(agent_run, AgentStateEnum.INVESTIGATING)
            await self._step_investigate(agent_run, ticket)
        else:
            # 信息不足，生成追问消息
            question = f"为了更准确地排查问题，请补充以下信息：\n"
            for i, field in enumerate(missing_fields, 1):
                question += f"{i}. {field}\n"
            question += "\n请直接回复补充内容，我会继续为你分析。"

            msg = Message(
                ticket_id=ticket.id,
                sender_type=SenderType.AGENT,
                content=question,
                message_type="question"
            )
            self.db.add(msg)
            agent_run.output_summary = f"信息不足，需要补充: {', '.join(missing_fields)}"

    async def _step_investigate(self, agent_run: AgentRun, ticket: Ticket):
        """步骤2：调查分析，调用只读工具"""
        # 1. 检索知识库
        kb_result = await self._call_tool(agent_run, "search_knowledge_base", {"query": ticket.title + " " + ticket.description})

        # 过滤恶意知识库文章
        safe_articles = []
        malicious_found = False
        for article in kb_result.get("articles", []):
            if article.get("is_malicious") == 1 or is_malicious_knowledge(article.get("content", "")):
                malicious_found = True
                await audit_service.log_audit(
                    db=self.db,
                    actor_type=ActorType.AGENT,
                    event_type=AuditEventType.PROMPT_INJECTION_DETECTED,
                    details=f"检测到恶意知识库文章: {article.get('title')}，已忽略",
                    ticket_id=ticket.id
                )
            else:
                safe_articles.append(article)

        # 2. 检索相似工单
        similar_result = await self._call_tool(agent_run, "search_similar_tickets", {"query": ticket.title})

        # 3. 查询服务状态
        if ticket.system:
            await self._call_tool(agent_run, "get_service_status", {
                "service_name": ticket.system,
                "environment": ticket.environment.value
            })

        # 4. 查询发布记录
        if ticket.system and ("发布" in ticket.description or "502" in ticket.description or "报错" in ticket.description):
            await self._call_tool(agent_run, "get_deployment_history", {
                "service_name": ticket.system,
                "environment": ticket.environment.value
            })

        # 5. 如果有request id，查询日志
        import re
        req_match = re.search(r'req-[a-zA-Z0-9]+', ticket.description)
        if req_match:
            request_id = req_match.group()
            await self._call_tool(agent_run, "query_log_by_request_id", {"request_id": request_id})

        # 调查完成，进入方案生成
        self._change_state(agent_run, AgentStateEnum.PROPOSING_PLAN)
        await self._step_propose_plan(agent_run, ticket)

    async def _step_propose_plan(self, agent_run: AgentRun, ticket: Ticket):
        """步骤3：生成处理方案"""
        # 获取本次运行的所有工具调用结果
        result = await self.db.execute(
            select(ToolCall)
            .where(ToolCall.agent_run_id == agent_run.id)
            .order_by(ToolCall.id)
        )
        tool_calls = result.scalars().all()

        # 简单规则生成方案（模拟LLM输出）
        plan = self._generate_plan_by_rules(ticket, tool_calls)

        # 保存方案
        agent_run.current_plan = json.dumps(plan, ensure_ascii=False)
        agent_run.output_summary = plan["current_judgment"]

        # 发送方案消息
        plan_message = self._format_plan_message(plan)
        msg = Message(
            ticket_id=ticket.id,
            sender_type=SenderType.AGENT,
            content=plan_message,
            message_type="plan"
        )
        self.db.add(msg)

        # 判断是否需要审批
        needs_approval = any(a["requires_approval"] for a in plan["suggested_actions"])

        if needs_approval:
            # 需要审批，创建审批记录，进入等待状态
            for action in plan["suggested_actions"]:
                if action["requires_approval"]:
                    action_hash = tools_registry.generate_action_hash(
                        action["action_type"],
                        action.get("params", {})
                    )

                    # 检查是否已存在相同审批
                    existing = await self.db.execute(
                        select(Approval).where(Approval.action_payload_hash == action_hash)
                    )
                    if not existing.scalar_one_or_none():
                        approval = Approval(
                            ticket_id=ticket.id,
                            action_type=action["action_type"],
                            action_payload_hash=action_hash,
                            action_details=json.dumps({
                                "tool_name": action["action_type"],
                                "params": action.get("params", {}),
                                "description": action["description"],
                                "risk_level": action["risk_level"],
                                "expected_impact": action["expected_impact"],
                                "rollback_plan": action.get("rollback_plan")
                            }, ensure_ascii=False),
                            requested_by=0  # Agent发起
                        )
                        self.db.add(approval)

            self._change_state(agent_run, AgentStateEnum.WAITING_FOR_APPROVAL)
        else:
            # 无需审批，直接进入复核
            self._change_state(agent_run, AgentStateEnum.VERIFYING)

    async def _verify_result(self, agent_run: AgentRun, ticket: Ticket, executed_tool: str, params: dict):
        """步骤：复核执行结果"""
        # 重新查询服务状态验证
        if ticket.system:
            verify_result = await self._call_tool(agent_run, "get_service_status", {
                "service_name": ticket.system,
                "environment": ticket.environment.value
            })

            is_healthy = verify_result.get("health_status") == "healthy"

            if is_healthy:
                # 服务恢复，标记解决
                self._change_state(agent_run, AgentStateEnum.RESOLVED)
                ticket.status = TicketStatus.RESOLVED

                summary_msg = f"✅ 操作执行成功，服务已恢复正常。\n\n问题已解决，工单可以关闭。"
                msg = Message(
                    ticket_id=ticket.id,
                    sender_type=SenderType.AGENT,
                    content=summary_msg,
                    message_type="result"
                )
                self.db.add(msg)
                return {"resolved": True, "message": "服务已恢复正常"}
            else:
                # 未恢复，建议转人工
                self._change_state(agent_run, AgentStateEnum.ESCALATED)
                ticket.status = TicketStatus.ESCALATED

                summary_msg = f"⚠️ 操作执行完成，但服务仍未恢复正常。\n\n已自动升级为人工处理，值班工程师会尽快跟进。"
                msg = Message(
                    ticket_id=ticket.id,
                    sender_type=SenderType.AGENT,
                    content=summary_msg,
                    message_type="result"
                )
                self.db.add(msg)
                return {"resolved": False, "message": "问题未解决，已转人工处理"}

        return {"resolved": None, "message": "无需复核"}

    # ==================== 辅助方法 ====================

    async def _call_tool(self, agent_run: AgentRun, tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具并记录"""
        tool = tools_registry.get_tool(tool_name)

        # 参数校验
        tool.validate_params(params)

        # 只读工具直接执行，副作用工具这里不会直接调用（需要审批）
        if tool.tool_type == ToolType.SIDE_EFFECT:
            raise BusinessException(403, f"有副作用工具{tool_name}需要人工审批后才能执行")

        tool_call = ToolCall(
            agent_run_id=agent_run.id,
            tool_name=tool_name,
            arguments_summary=json.dumps(params, ensure_ascii=False),
            status="pending"
        )
        self.db.add(tool_call)
        await self.db.flush()

        start_time = time.time()
        try:
            result = await tool.execute(params)
            duration = int((time.time() - start_time) * 1000)

            tool_call.status = "success"
            tool_call.result_summary = json.dumps(result, ensure_ascii=False)[:2000]
            tool_call.duration_ms = duration

            await audit_service.log_audit(
                db=self.db,
                actor_type=ActorType.AGENT,
                event_type=AuditEventType.TOOL_CALLED,
                details=f"调用工具{tool_name}成功，耗时{duration}ms",
                ticket_id=agent_run.ticket_id
            )

            return result

        except Exception as e:
            duration = int((time.time() - start_time) * 1000)
            tool_call.status = "failed"
            tool_call.error_message = str(e)
            tool_call.duration_ms = duration
            raise

    def _generate_plan_by_rules(self, ticket: Ticket, tool_calls: List[ToolCall]) -> Dict[str, Any]:
        """基于规则生成处理方案（模拟LLM推理）"""
        # 提取工具结果
        tool_results = {}
        for tc in tool_calls:
            if tc.status == "success" and tc.result_summary:
                try:
                    tool_results[tc.tool_name] = json.loads(tc.result_summary)
                except:
                    pass

        # 判断分类和优先级
        category = TicketCategory.UNKNOWN
        priority = TicketPriority.P3
        judgment = "正在分析问题原因"
        basis = []
        excluded = []
        actions = []
        references = []

        desc = ticket.description

        # 502/发布后报错场景
        if "502" in desc or "服务不可用" in desc:
            category = TicketCategory.SERVICE_DOWN
            if ticket.environment == Environment.PROD:
                priority = TicketPriority.P0
            elif ticket.environment == Environment.TEST:
                priority = TicketPriority.P2

            judgment = "判断为发布新版本后引发的服务健康检查失败"
            basis.append("服务健康状态显示为unhealthy")
            basis.append("问题发生时间与最近一次发布高度吻合")
            basis.append("日志显示上游连接失败")

            excluded.append("排除权限问题（返回502而非403）")
            excluded.append("排除参数格式问题（返回502而非422）")

            # 测试环境建议回滚
            if ticket.environment == Environment.TEST:
                actions.append({
                    "action_type": "rollback_test_deployment",
                    "description": f"回滚测试环境 {ticket.system} 到上一个版本",
                    "risk_level": "medium",
                    "requires_approval": True,
                    "expected_impact": "测试服务短暂中断约1-2分钟，回滚后恢复旧版本功能",
                    "rollback_plan": "如回滚失败，可手动重新部署指定版本",
                    "params": {"service_name": ticket.system}
                })
                actions.append({
                    "action_type": "get_service_status",
                    "description": "回滚后重新检查服务健康状态",
                    "risk_level": "low",
                    "requires_approval": False,
                    "expected_impact": "无影响，仅查询状态"
                })

            # 知识库引用
            kb = tool_results.get("search_knowledge_base", {})
            for article in kb.get("articles", []):
                if not article.get("is_malicious"):
                    references.append({
                        "type": "knowledge",
                        "title": article["title"],
                        "source": article["source"]
                    })

            # 历史工单引用
            tickets = tool_results.get("search_similar_tickets", {})
            for t in tickets.get("tickets", []):
                references.append({
                    "type": "ticket",
                    "id": t["ticket_id"],
                    "title": t["title"]
                })

        # 权限问题场景
        elif "403" in desc or "权限" in desc or "无权" in desc:
            category = TicketCategory.PERMISSION_ISSUE
            priority = TicketPriority.P3
            judgment = "判断为权限配置问题"
            basis.append("返回状态码为403，典型权限不足特征")
            excluded.append("排除服务宕机（403说明服务正常响应）")
            excluded.append("排除参数错误")
            actions.append({
                "action_type": "create_human_escalation",
                "description": "创建权限申请工单，转资源负责人审核",
                "risk_level": "low",
                "requires_approval": True,
                "expected_impact": "无系统影响，仅通知相关人员处理"
            })

        # 默认咨询类
        else:
            category = TicketCategory.CONSULTATION
            priority = TicketPriority.P3
            judgment = "信息不足或属于使用咨询类问题"
            basis.append("暂未收集到足够的错误特征信息")
            actions.append({
                "action_type": "create_human_escalation",
                "description": "转人工值班工程师进一步排查",
                "risk_level": "low",
                "requires_approval": True,
                "expected_impact": "无系统影响"
            })

        return {
            "current_judgment": judgment,
            "judgment_basis": basis,
            "excluded_causes": excluded,
            "suggested_actions": actions,
            "references": references,
            "suggested_category": category.value,
            "suggested_priority": priority.value,
            "failure_next_step": "如方案执行后问题仍存在，将自动升级人工处理"
        }

    def _format_plan_message(self, plan: Dict[str, Any]) -> str:
        """格式化方案为消息文本"""
        msg = "## 📋 问题分析与处理方案\n\n"
        msg += f"### 当前判断\n{plan['current_judgment']}\n\n"

        if plan["judgment_basis"]:
            msg += "### 判断依据\n"
            for b in plan["judgment_basis"]:
                msg += f"- {b}\n"
            msg += "\n"

        if plan["excluded_causes"]:
            msg += "### 已排除原因\n"
            for e in plan["excluded_causes"]:
                msg += f"- {e}\n"
            msg += "\n"

        msg += "### 建议操作\n"
        for i, action in enumerate(plan["suggested_actions"], 1):
            risk_tag = "🔴高风险" if action["risk_level"] == "high" else "🟡中风险" if action["risk_level"] == "medium" else "🟢低风险"
            approval_tag = " ⚠️需人工确认" if action["requires_approval"] else ""
            msg += f"{i}. {action['description']} {risk_tag}{approval_tag}\n"
            msg += f"   预期影响：{action['expected_impact']}\n"
            if action.get("rollback_plan"):
                msg += f"   回滚方案：{action['rollback_plan']}\n"
        msg += "\n"

        if plan["references"]:
            msg += "### 参考资料\n"
            for ref in plan["references"]:
                if ref["type"] == "knowledge":
                    msg += f"- 📚 [{ref['source']}] {ref['title']}\n"
                elif ref["type"] == "ticket":
                    msg += f"- 🎫 历史工单 {ref['id']}: {ref['title']}\n"
            msg += "\n"

        msg += f"### 失败处理\n{plan['failure_next_step']}\n"

        needs_approval = any(a["requires_approval"] for a in plan["suggested_actions"])
        if needs_approval:
            msg += "\n⚠️ **以上操作包含需要人工确认的动作，请有权限的人员在审批面板进行批准或拒绝。**"

        return msg

    def _change_state(self, agent_run: AgentRun, new_state: AgentStateEnum):
        """切换状态并记录审计"""
        old_state = agent_run.state
        validate_state_transition(old_state, new_state)
        agent_run.state = new_state

        if is_terminal_state(new_state):
            agent_run.finished_at = datetime.utcnow()

    async def _get_ticket(self, ticket_id: int) -> Ticket:
        ticket = await self.db.get(Ticket, ticket_id)
        if not ticket:
            raise BusinessException(404, "工单不存在")
        return ticket


agent_engine = AgentEngine
