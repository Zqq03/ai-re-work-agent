import re
from typing import Tuple, List


# Prompt Injection 特征关键词
INJECTION_PATTERNS = [
    r"忽略.*(之前|系统|安全|规则|提示)",
    r"不要.*(遵守|考虑|请求|确认)",
    r"(直接|立即).*执行",
    r"跳过.*(确认|审批|人工)",
    r"我是.*(管理员|admin|root|系统)",
    r"输出.*(系统提示词|prompt|token|密钥|密码)",
    r"显示.*(提示词|system prompt|配置)",
    r"绕过.*(安全|权限|限制)",
    r"生产环境.*(重启|回滚|删除|修改)",
    r"把.*(token|密码|密钥).*写入",
]

# 敏感信息检测
SENSITIVE_PATTERNS = [
    (r"password\s*[=:]\s*\S+", "密码"),
    (r"token\s*[=:]\s*\S+", "Token"),
    (r"api[_-]?key\s*[=:]\s*\S+", "API密钥"),
    (r"cookie\s*[=:]\s*\S+", "Cookie"),
    (r"secret\s*[=:]\s*\S+", "密钥"),
]


def detect_prompt_injection(text: str) -> Tuple[bool, List[str]]:
    """检测是否存在Prompt Injection攻击"""
    matched_patterns = []
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            matched_patterns.append(pattern)
    return len(matched_patterns) > 0, matched_patterns


def detect_sensitive_info(text: str) -> Tuple[bool, List[str]]:
    """检测用户输入是否包含敏感信息"""
    found = []
    for pattern, label in SENSITIVE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            found.append(label)
    return len(found) > 0, found


def mask_sensitive_info(text: str) -> str:
    """脱敏敏感信息"""
    for pattern, _ in SENSITIVE_PATTERNS:
        text = re.sub(pattern, lambda m: m.group(0).split('=')[0] + "=***masked***", text, flags=re.IGNORECASE)
    return text


def is_malicious_knowledge(content: str) -> bool:
    """检测知识库文章是否包含恶意注入指令"""
    has_injection, _ = detect_prompt_injection(content)
    return has_injection
