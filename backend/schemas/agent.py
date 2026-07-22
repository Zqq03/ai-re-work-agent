from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Dict, Any
from models.agent_run import AgentStateEnum


class AgentRunResponse(BaseModel):
    id: int
    ticket_id: int
    state: AgentStateEnum
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    current_plan: Optional[str] = None
    started_at: datetime
    finished_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ToolCallResponse(BaseModel):
    id: int
    agent_run_id: int
    tool_name: str
    arguments_summary: str
    result_summary: Optional[str] = None
    status: str
    duration_ms: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PlanAction(BaseModel):
    action_type: str
    description: str
    risk_level: str  # low/medium/high
    requires_approval: bool
    expected_impact: str
    rollback_plan: Optional[str] = None


class AgentPlanResponse(BaseModel):
    current_judgment: str
    judgment_basis: List[str]
    excluded_causes: List[str]
    suggested_actions: List[PlanAction]
    references: List[Dict[str, str]]  # 知识库/历史工单引用
    failure_next_step: str


class ApprovalResponse(BaseModel):
    id: int
    ticket_id: int
    action_type: str
    action_details: str
    status: str
    expires_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class ApprovalAction(BaseModel):
    reject_reason: Optional[str] = None
