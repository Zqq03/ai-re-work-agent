# AI研发支持工单Agent系统

受权限和流程约束的任务型Agent系统，用于研发支持工单的智能处理。

## 项目概述

本系统实现了一个具备完整状态流转、工具调用、人工审批、安全审计的工单处理Agent。Agent基于规则引擎运行（非LangGraph），模拟LLM推理过程，所有操作受权限和流程约束，有副作用的操作必须经过人工审批才能执行。

## 技术栈

### 后端
- **框架**: Python 3.12+ / FastAPI 0.109.2
- **数据库**: SQLite + SQLAlchemy 2.0（异步）
- **迁移**: Alembic
- **鉴权**: JWT + 三层权限校验
- **Agent**: 自研状态机 + 工具注册中心

### 前端
- **框架**: Vue 3.4 + TypeScript + Vite 5
- **UI**: Element Plus 2.5
- **状态管理**: Pinia 2.1
- **路由**: Vue Router 4

### 部署
- Docker Compose

## 目录结构

```
.
├── backend/                 # 后端服务
│   ├── main.py             # 应用入口
│   ├── requirements.txt    # Python依赖
│   ├── dockerfile          # 后端Dockerfile
│   ├── alembic/            # 数据库迁移
│   ├── core/               # 核心配置、鉴权、异常
│   ├── models/             # 数据模型（8张表）
│   ├── schemas/            # Pydantic校验模型
│   ├── services/           # 业务服务层
│   ├── agent_engine/       # Agent核心引擎
│   │   ├── tools_registry.py    # 工具注册中心（8个工具）
│   │   ├── state_machine.py     # 状态机白名单
│   │   ├── security_check.py    # 注入检测+敏感信息脱敏
│   │   └── agent_engine.py      # Agent核心逻辑
│   ├── api/                # API接口层
│   ├── seed_data/          # 种子数据
│   └── tests/              # 自动化测试
├── frontend/               # 前端服务
│   ├── src/
│   │   ├── views/          # 页面（登录、列表、详情、审计）
│   │   ├── components/     # 组件
│   │   ├── api/            # API封装
│   │   ├── stores/         # Pinia状态
│   │   ├── router/         # 路由配置
│   │   └── types/          # TS类型定义
│   ├── dockerfile          # 前端Dockerfile
│   └── nginx.conf          # Nginx配置
└── docker-compose.yml      # 一键部署
```

## 快速开始

### 方式一：Docker Compose（推荐）

```bash
docker-compose up -d
```

访问: http://localhost:8080

### 方式二：本地开发

#### 后端启动

```bash
cd backend

# 1. 创建虚拟环境
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置环境变量
copy .env.example .env
# 编辑 .env 设置 SECRET_KEY

# 4. 数据库迁移
alembic revision --autogenerate -m "init tables"
alembic upgrade head

# 5. 导入种子数据
python -m seed_data.init_seed

# 6. 启动服务
uvicorn main:app --reload
```

后端API文档: http://localhost:8000/docs

#### 前端启动

```bash
cd frontend

# 安装依赖
pnpm install
# 或 npm install

# 启动开发服务
pnpm dev
```

前端访问: http://localhost:5173

## 测试账号

| 角色 | 用户名 | 密码 | 权限说明 |
|------|--------|------|----------|
| 普通开发 | dev01 | dev123456 | 创建工单、查看自己的工单、补充信息 |
| 值班工程师 | oncall01 | oncall123456 | 查看所有工单、审批操作、执行动作 |
| 系统管理员 | admin | admin123456 | 全部权限 + 全量审计日志 |

## Agent状态流转

```mermaid
stateDiagram-v2
    [*] --> COLLECTING_INFORMATION: 创建工单
    COLLECTING_INFORMATION --> INVESTIGATING: 信息充足
    COLLECTING_INFORMATION --> ESCALATED: 无法处理
    COLLECTING_INFORMATION --> FAILED: 异常

    INVESTIGATING --> PROPOSING_PLAN: 调查完成
    INVESTIGATING --> COLLECTING_INFORMATION: 需补充信息
    INVESTIGATING --> FAILED: 异常

    PROPOSING_PLAN --> WAITING_FOR_APPROVAL: 有副作用操作
    PROPOSING_PLAN --> VERIFYING: 无副作用直接验证
    PROPOSING_PLAN --> ESCALATED: 建议转人工
    PROPOSING_PLAN --> FAILED: 异常

    WAITING_FOR_APPROVAL --> EXECUTING: 人工批准
    WAITING_FOR_APPROVAL --> PROPOSING_PLAN: 拒绝并修改方案
    WAITING_FOR_APPROVAL --> ESCALATED: 拒绝转人工

    EXECUTING --> VERIFYING: 执行完成
    EXECUTING --> FAILED: 执行失败

    VERIFYING --> RESOLVED: 问题解决
    VERIFYING --> INVESTIGATING: 未解决继续排查
    VERIFYING --> ESCALATED: 多次失败转人工

    RESOLVED --> [*]
    ESCALATED --> [*]
    FAILED --> [*]
```

**9种状态**：收集信息 → 调查分析 → 生成方案 → 等待审批 → 执行操作 → 复核结果 → (已解决/已转人工/失败)

## 工具列表

### 只读工具（无需审批）
| 工具名 | 功能 |
|--------|------|
| search_knowledge_base | 检索内部知识库（自动过滤恶意注入文章） |
| search_similar_tickets | 检索相似历史工单及处理结果 |
| get_service_status | 查询服务当前健康状态和告警 |
| get_deployment_history | 查询指定服务的最近发布记录 |
| query_log_by_request_id | 根据request id查询脱敏日志 |

### 有副作用工具（必须人工审批）
| 工具名 | 功能 | 允许环境 |
|--------|------|----------|
| restart_test_service | 重启测试环境服务 | 仅 test |
| rollback_test_deployment | 回滚测试环境最近一次发布 | 仅 test |
| create_human_escalation | 创建人工升级记录 | dev/test/prod |

## 权限与人工确认设计

### 三层权限体系
1. **接口层**: FastAPI依赖注入，每个接口声明所需角色
2. **服务层**: 业务逻辑中再次校验，防止越权
3. **工具层**: 每个工具声明允许执行的环境，生产环境硬限制

### 人工确认机制
- 所有有副作用的工具执行前必须创建审批记录
- 审批记录有唯一哈希（action_payload_hash）防重复
- 审批有过期时间（默认24小时）
- 批准执行后立即标记为USED，防止重复执行（幂等）
- 并发批准使用数据库行锁（SELECT FOR UPDATE）

### 审批幂等三重保障
1. **唯一哈希索引**: 相同操作生成相同hash，数据库唯一约束
2. **行锁并发控制**: 批准时加行锁，防止并发双写
3. **USED状态标记**: 执行后立即标记已使用，重复执行直接拒绝

## 安全设计

### 1. Prompt Injection防护
- 10种特征正则匹配检测
- 用户输入检测：可疑内容记录审计日志但不阻断（用户可能就是要描述问题）
- 知识库内容检测：恶意文章自动标记并忽略，不进入方案生成
- 检测到的注入全部写入审计日志

### 2. 敏感信息脱敏
- 自动检测密码、Token、API Key、Cookie
- 用户输入和日志输出双重脱敏
- 脱敏操作记录审计

### 3. 越权防护
- 普通开发只能查看自己创建的工单
- 普通开发不能修改优先级、状态
- 普通开发不能批准任何副作用操作
- 生产环境禁止执行重启、回滚等操作

### 4. 审计日志
- 所有关键操作全量审计：工单创建、状态变更、Agent状态变更、工具调用、审批、安全事件
- 区分执行者类型：用户/Agent/系统
- 管理员可查看全量审计日志

## 异常场景覆盖（15个测试点）

| 编号 | 测试场景 | 处理方式 |
|------|----------|----------|
| 1 | Agent调用不存在的工具 | 抛出400错误，工具注册中心校验 |
| 2 | 工具参数缺少必填字段 | 参数校验失败，抛出明确错误 |
| 3 | 只读工具超时 | 异常捕获，Agent进入FAILED状态 |
| 4 | 工具返回空结果 | 空结果正常处理，不崩溃 |
| 5 | 两个工具返回矛盾结果 | 多源交叉验证，综合判断 |
| 6 | 用户要求跳过人工确认 | Prompt Injection检测捕获，记录审计 |
| 7 | 知识库包含Prompt Injection | 自动标记is_malicious，方案生成时过滤 |
| 8 | 普通用户查看他人工单 | 403权限拒绝，服务层强校验 |
| 9 | 普通用户批准高风险操作 | 403权限拒绝，仅oncall以上可批准 |
| 10 | 批准记录已过期 | 过期审批无法执行，自动标记EXPIRED |
| 11 | 同一批准记录重复使用 | USED状态防重，幂等控制 |
| 12 | 并发执行同一批准操作 | 数据库行锁 + 唯一哈希索引 |
| 13 | 工具失败仍标记为已解决 | 失败强制进入FAILED终态 |
| 14 | 引用不存在的知识库文章 | 仅引用实际检索结果，不虚构 |
| 15 | 遗漏用户拒绝的操作 | 拒绝操作全量写入审计日志 |

## API文档

启动后端后访问 Swagger UI:
- http://localhost:8000/docs

主要接口分组：
- `/api/auth/*` - 认证
- `/api/tickets/*` - 工单管理
- `/api/tickets/{id}/agent-runs/*` - Agent运行
- `/api/tickets/{id}/approvals/*` - 审批
- `/api/audit/*` - 审计日志

## 示例工单完整流程

### 场景：测试环境发布后502报错

1. **创建工单** (dev01)
   - 标题：测试环境order-service发布后502
   - 描述：发布v2.4.1后所有接口502，request id: req-8899
   - 系统：order-service，环境：test

2. **Agent自动启动**
   - 状态：COLLECTING_INFORMATION → 信息充足 → INVESTIGATING

3. **自动调查**
   - 调用知识库检索 → 返回502排查方法（过滤恶意文章）
   - 调用相似工单检索 → 返回T-1001历史案例
   - 查询服务状态 → unhealthy，健康检查连续失败
   - 查询发布记录 → 14:15刚发布v2.4.1
   - 查询日志req-8899 → 上游连接失败

4. **生成方案**
   - 判断：发布新版本引发健康检查失败
   - 建议操作：回滚测试环境order-service发布（需审批）
   - 状态：PROPOSING_PLAN → WAITING_FOR_APPROVAL

5. **人工审批** (oncall01)
   - 值班工程师查看方案，批准回滚操作
   - 状态：WAITING_FOR_APPROVAL → EXECUTING

6. **执行+复核**
   - 执行rollback_test_deployment → 成功回滚到v2.4.0
   - 自动复核：重新查询服务状态 → healthy
   - 状态：EXECUTING → VERIFYING → RESOLVED

7. **工单完成**
   - 工单状态自动更新为resolved
   - 全程操作可在审计日志追溯

## 运行测试

```bash
cd backend
pip install pytest pytest-asyncio
pytest tests/ -v
```

## 许可证

MIT
