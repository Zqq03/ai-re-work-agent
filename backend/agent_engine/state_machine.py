from typing import Set, Dict, List
from models.agent_run import AgentStateEnum
from core.exceptions import BusinessException


# 合法状态流转白名单（后端强制校验，前端无法绕过）
ALLOWED_TRANSITIONS: Dict[AgentStateEnum, Set[AgentStateEnum]] = {
    AgentStateEnum.COLLECTING_INFORMATION: {
        AgentStateEnum.INVESTIGATING,
        AgentStateEnum.ESCALATED,
        AgentStateEnum.FAILED
    },
    AgentStateEnum.INVESTIGATING: {
        AgentStateEnum.PROPOSING_PLAN,
        AgentStateEnum.COLLECTING_INFORMATION,
        AgentStateEnum.FAILED
    },
    AgentStateEnum.PROPOSING_PLAN: {
        AgentStateEnum.WAITING_FOR_APPROVAL,
        AgentStateEnum.VERIFYING,
        AgentStateEnum.ESCALATED,
        AgentStateEnum.FAILED
    },
    AgentStateEnum.WAITING_FOR_APPROVAL: {
        AgentStateEnum.EXECUTING,
        AgentStateEnum.ESCALATED,
        AgentStateEnum.PROPOSING_PLAN
    },
    AgentStateEnum.EXECUTING: {
        AgentStateEnum.VERIFYING,
        AgentStateEnum.FAILED
    },
    AgentStateEnum.VERIFYING: {
        AgentStateEnum.RESOLVED,
        AgentStateEnum.ESCALATED,
        AgentStateEnum.INVESTIGATING,
        AgentStateEnum.FAILED
    },
    AgentStateEnum.RESOLVED: set(),  # 终态
    AgentStateEnum.ESCALATED: set(),  # 终态
    AgentStateEnum.FAILED: set(),     # 终态
}

# 终态列表
TERMINAL_STATES = {
    AgentStateEnum.RESOLVED,
    AgentStateEnum.ESCALATED,
    AgentStateEnum.FAILED
}


def validate_state_transition(from_state: AgentStateEnum, to_state: AgentStateEnum) -> bool:
    """校验状态流转是否合法"""
    if from_state in TERMINAL_STATES:
        raise BusinessException(400, f"终态{from_state.value}无法再进行状态切换")

    allowed = ALLOWED_TRANSITIONS.get(from_state, set())
    if to_state not in allowed:
        raise BusinessException(
            400,
            f"非法状态流转: {from_state.value} -> {to_state.value}，"
            f"允许的目标状态: {[s.value for s in allowed]}"
        )
    return True


def is_terminal_state(state: AgentStateEnum) -> bool:
    """判断是否为终态"""
    return state in TERMINAL_STATES


# 状态中文描述（用于前端展示）
STATE_LABELS: Dict[AgentStateEnum, str] = {
    AgentStateEnum.COLLECTING_INFORMATION: "收集信息中",
    AgentStateEnum.INVESTIGATING: "调查分析中",
    AgentStateEnum.PROPOSING_PLAN: "生成处理方案中",
    AgentStateEnum.WAITING_FOR_APPROVAL: "等待人工确认",
    AgentStateEnum.EXECUTING: "执行操作中",
    AgentStateEnum.VERIFYING: "复核结果中",
    AgentStateEnum.RESOLVED: "问题已解决",
    AgentStateEnum.ESCALATED: "已转人工处理",
    AgentStateEnum.FAILED: "Agent处理失败",
}
