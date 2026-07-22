import request from '@/utils/request'
import type {
  Ticket, TicketListResponse, TicketCreateForm,
  Message, AgentRun, ToolCall, Approval
} from '@/types'

// 获取工单列表
export function getTicketList(params: {
  status?: string
  priority?: string
  category?: string
  system?: string
  page?: number
  page_size?: number
}) {
  return request.get<any, TicketListResponse>('/tickets', { params })
}

// 创建工单
export function createTicket(data: TicketCreateForm) {
  return request.post<any, Ticket>('/tickets', data)
}

// 获取工单详情
export function getTicketDetail(ticketId: number) {
  return request.get<any, Ticket>(`/tickets/${ticketId}`)
}

// 获取工单消息
export function getTicketMessages(ticketId: number) {
  return request.get<any, Message[]>(`/tickets/${ticketId}/messages`)
}

// 发送消息
export function sendTicketMessage(ticketId: number, content: string) {
  return request.post<any, Message>(`/tickets/${ticketId}/messages`, { content })
}

// 获取Agent运行记录
export function getAgentRuns(ticketId: number) {
  return request.get<any, AgentRun[]>(`/tickets/${ticketId}/agent-runs`)
}

// 获取工具调用记录
export function getToolCalls(ticketId: number, runId: number) {
  return request.get<any, ToolCall[]>(`/tickets/${ticketId}/agent-runs/${runId}/tool-calls`)
}

// 获取审批列表
export function getApprovals(ticketId: number) {
  return request.get<any, Approval[]>(`/tickets/${ticketId}/approvals`)
}

// 批准操作
export function approveAction(ticketId: number, approvalId: number) {
  return request.post<any, Approval>(`/tickets/${ticketId}/approvals/${approvalId}/approve`)
}

// 拒绝操作
export function rejectAction(ticketId: number, approvalId: number, rejectReason?: string) {
  return request.post<any, Approval>(`/tickets/${ticketId}/approvals/${approvalId}/reject`, {
    reject_reason: rejectReason
  })
}

// 获取工单审计日志
export function getTicketAuditLog(ticketId: number, params?: { page?: number; page_size?: number }) {
  return request.get<any, any>(`/audit/tickets/${ticketId}`, { params })
}
