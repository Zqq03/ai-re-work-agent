// 用户相关类型
export enum UserRole {
  DEVELOPER = 'developer',
  ONCALL_ENGINEER = 'oncall',
  ADMIN = 'admin'
}

export interface User {
  id: number
  name: string
  username: string
  role: UserRole
  created_at: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
}

// 工单相关类型
export enum TicketStatus {
  OPEN = 'open',
  IN_PROGRESS = 'in_progress',
  RESOLVED = 'resolved',
  ESCALATED = 'escalated',
  CLOSED = 'closed'
}

export enum TicketPriority {
  P0 = 'P0',
  P1 = 'P1',
  P2 = 'P2',
  P3 = 'P3'
}

export enum TicketCategory {
  API_ERROR = '接口错误',
  SERVICE_DOWN = '服务不可用',
  DEPLOY_FAIL = '发布失败',
  PERMISSION_ISSUE = '权限问题',
  CONFIG_ISSUE = '配置问题',
  PERFORMANCE_ISSUE = '性能问题',
  CONSULTATION = '使用咨询',
  UNKNOWN = '无法判断'
}

export enum Environment {
  DEV = 'dev',
  TEST = 'test',
  PROD = 'prod'
}

export interface Ticket {
  id: number
  title: string
  description: string
  system: string
  environment: Environment
  category: TicketCategory
  priority: TicketPriority
  status: TicketStatus
  creator_id: number
  assignee_id?: number
  tried_steps?: string
  error_log?: string
  created_at: string
  updated_at: string
}

export interface TicketListResponse {
  total: number
  items: Ticket[]
  page: number
  page_size: number
}

export interface TicketCreateForm {
  title: string
  description: string
  system: string
  environment: Environment
  tried_steps?: string
  error_log?: string
}

// 消息相关
export enum SenderType {
  USER = 'user',
  AGENT = 'agent',
  SYSTEM = 'system'
}

export interface Message {
  id: number
  ticket_id: number
  sender_type: SenderType
  content: string
  message_type?: string
  created_at: string
}

// Agent相关
export enum AgentStateEnum {
  COLLECTING_INFORMATION = 'COLLECTING_INFORMATION',
  INVESTIGATING = 'INVESTIGATING',
  PROPOSING_PLAN = 'PROPOSING_PLAN',
  WAITING_FOR_APPROVAL = 'WAITING_FOR_APPROVAL',
  EXECUTING = 'EXECUTING',
  VERIFYING = 'VERIFYING',
  RESOLVED = 'RESOLVED',
  ESCALATED = 'ESCALATED',
  FAILED = 'FAILED'
}

export interface AgentRun {
  id: number
  ticket_id: number
  state: AgentStateEnum
  input_summary?: string
  output_summary?: string
  current_plan?: string
  started_at: string
  finished_at?: string
}

export interface ToolCall {
  id: number
  agent_run_id: number
  tool_name: string
  arguments_summary: string
  result_summary?: string
  status: string
  duration_ms?: number
  created_at: string
}

// 审批相关
export enum ApprovalStatus {
  PENDING = 'pending',
  APPROVED = 'approved',
  REJECTED = 'rejected',
  EXPIRED = 'expired',
  USED = 'used'
}

export interface Approval {
  id: number
  ticket_id: number
  action_type: string
  action_details: string
  status: ApprovalStatus
  expires_at: string
  created_at: string
}

// 通用API响应
export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}
