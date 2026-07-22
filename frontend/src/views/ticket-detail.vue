<template>
  <div class="ticket-detail-page" v-loading="loading">
    <!-- 工单基本信息 -->
    <el-card class="ticket-info-card">
      <div class="ticket-header">
        <div>
          <h2 class="ticket-title">#{{ ticket?.id }} {{ ticket?.title }}</h2>
          <div class="ticket-meta">
            <el-tag :type="priorityTagType(ticket?.priority)" size="small">
              {{ ticket?.priority }}
            </el-tag>
            <el-tag :type="statusTagType(ticket?.status)" size="small" style="margin-left: 8px">
              {{ statusLabel(ticket?.status) }}
            </el-tag>
            <el-tag :type="envTagType(ticket?.environment)" size="small" style="margin-left: 8px">
              {{ envLabel(ticket?.environment) }}
            </el-tag>
            <span class="meta-text">系统: {{ ticket?.system }}</span>
            <span class="meta-text">分类: {{ ticket?.category }}</span>
            <span class="meta-text">创建: {{ ticket?.created_at }}</span>
          </div>
        </div>
        <div>
          <el-tag v-if="agentState" :type="agentStateTagType" size="large">
            <el-icon style="margin-right: 4px"><Cpu /></el-icon>
            Agent: {{ agentStateLabel }}
          </el-tag>
        </div>
      </div>
    </el-card>

    <div class="content-layout">
      <!-- 左侧：对话区 -->
      <div class="chat-section">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>对话与处理过程</span>
              <el-button size="small" type="primary" @click="refreshMessages">
                <el-icon><Refresh /></el-icon>
                刷新
              </el-button>
            </div>
          </template>

          <div class="messages-container" ref="messagesContainer">
            <div
              v-for="msg in messages"
              :key="msg.id"
              class="message-item"
              :class="'msg-' + msg.sender_type"
            >
              <div class="message-avatar">
                <el-icon v-if="msg.sender_type === 'user'" size="20"><User /></el-icon>
                <el-icon v-else-if="msg.sender_type === 'agent'" size="20"><Cpu /></el-icon>
                <el-icon v-else size="20"><Warning /></el-icon>
              </div>
              <div class="message-bubble">
                <div class="message-sender">
                  {{ senderLabel(msg.sender_type) }}
                  <span class="message-time">{{ msg.created_at }}</span>
                </div>
                <div class="message-content" v-html="formatMessage(msg.content)"></div>
              </div>
            </div>

            <div v-if="messages.length === 0" class="empty-state">
              暂无消息
            </div>
          </div>

          <div class="input-area">
            <el-input
              v-model="inputMessage"
              type="textarea"
              :rows="3"
              placeholder="输入补充信息，发送后Agent会继续分析..."
              @keydown.ctrl.enter="sendMessage"
            />
            <div class="input-actions">
              <span class="tip">Ctrl + Enter 发送</span>
              <el-button type="primary" :loading="sending" @click="sendMessage">
                发送
              </el-button>
            </div>
          </div>
        </el-card>
      </div>

      <!-- 右侧：信息面板 -->
      <div class="side-panel">
        <!-- 审批面板 -->
        <el-card v-if="approvals.length > 0" class="panel-card">
          <template #header>
            <span><el-icon><CircleCheck /></el-icon> 待审批操作</span>
          </template>
          <div v-for="approval in pendingApprovals" :key="approval.id" class="approval-item">
            <div class="approval-action">{{ approval.action_type }}</div>
            <div class="approval-desc" v-if="approvalDetails[approval.id]">
              <p>描述: {{ approvalDetails[approval.id].description }}</p>
              <p>风险等级: {{ approvalDetails[approval.id].risk_level }}</p>
              <p>影响: {{ approvalDetails[approval.id].expected_impact }}</p>
            </div>
            <div class="approval-actions" v-if="userStore.isOncall">
              <el-button type="success" size="small" @click="handleApprove(approval.id)">
                批准
              </el-button>
              <el-button type="danger" size="small" @click="handleReject(approval.id)">
                拒绝
              </el-button>
            </div>
            <el-tag v-else size="small" type="warning">需要值班工程师审批</el-tag>
          </div>
        </el-card>

        <!-- 工具调用证据 -->
        <el-card class="panel-card">
          <template #header>
            <span><el-icon><Tools /></el-icon> 工具调用记录</span>
          </template>
          <div v-if="toolCalls.length === 0" class="empty-small">暂无记录</div>
          <div v-for="tc in toolCalls" :key="tc.id" class="tool-call-item" :class="'tool-' + tc.status">
            <div class="tool-header">
              <span class="tool-name">{{ tc.tool_name }}</span>
              <el-tag size="small" :type="tc.status === 'success' ? 'success' : tc.status === 'failed' ? 'danger' : 'warning'">
                {{ tc.status }}
              </el-tag>
            </div>
            <div class="tool-args" v-if="tc.arguments_summary">
              参数: {{ tc.arguments_summary }}
            </div>
            <div class="tool-result" v-if="tc.result_summary">
              结果: {{ tc.result_summary.substring(0, 150) }}{{ tc.result_summary.length > 150 ? '...' : '' }}
            </div>
            <div class="tool-duration" v-if="tc.duration_ms">
              耗时: {{ tc.duration_ms }}ms
            </div>
          </div>
        </el-card>

        <!-- 工单详情 -->
        <el-card class="panel-card">
          <template #header>
            <span><el-icon><InfoFilled /></el-icon> 工单详情</span>
          </template>
          <div class="detail-item">
            <label>问题描述</label>
            <p>{{ ticket?.description }}</p>
          </div>
          <div class="detail-item" v-if="ticket?.tried_steps">
            <label>已尝试操作</label>
            <p>{{ ticket.tried_steps }}</p>
          </div>
          <div class="detail-item" v-if="ticket?.error_log">
            <label>错误日志</label>
            <p class="error-log">{{ ticket.error_log }}</p>
          </div>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import { useUserStore } from '@/stores/user'
import {
  getTicketDetail, getTicketMessages, sendTicketMessage,
  getAgentRuns, getToolCalls, getApprovals, approveAction, rejectAction
} from '@/api/ticket'
import type { Ticket, Message, AgentRun, ToolCall, Approval, AgentStateEnum } from '@/types'

const route = useRoute()
const userStore = useUserStore()

const ticketId = computed(() => Number(route.params.id))
const loading = ref(false)
const sending = ref(false)

const ticket = ref<Ticket | null>(null)
const messages = ref<Message[]>([])
const agentRuns = ref<AgentRun[]>([])
const toolCalls = ref<ToolCall[]>([])
const approvals = ref<Approval[]>([])
const approvalDetails = reactive<Record<number, any>>({})
const inputMessage = ref('')
const messagesContainer = ref<HTMLElement>()

const currentAgentRun = computed(() => agentRuns.value[0])
const agentState = computed(() => currentAgentRun.value?.state)

const pendingApprovals = computed(() =>
  approvals.value.filter(a => a.status === 'pending')
)

const agentStateLabel = computed(() => {
  const map: Record<string, string> = {
    COLLECTING_INFORMATION: '收集信息中',
    INVESTIGATING: '调查分析中',
    PROPOSING_PLAN: '生成方案中',
    WAITING_FOR_APPROVAL: '等待人工确认',
    EXECUTING: '执行操作中',
    VERIFYING: '复核结果中',
    RESOLVED: '问题已解决',
    ESCALATED: '已转人工',
    FAILED: '处理失败'
  }
  return map[agentState.value || ''] || ''
})

const agentStateTagType = computed(() => {
  const terminalStates = ['RESOLVED', 'ESCALATED', 'FAILED']
  const waitingStates = ['WAITING_FOR_APPROVAL']
  if (terminalStates.includes(agentState.value || '')) {
    if (agentState.value === 'RESOLVED') return 'success'
    if (agentState.value === 'FAILED') return 'danger'
    return 'warning'
  }
  if (waitingStates.includes(agentState.value || '')) return 'danger'
  return 'primary'
})

async function loadAllData() {
  loading.value = true
  try {
    await Promise.all([
      loadTicket(),
      loadMessages(),
      loadAgentRuns(),
      loadApprovals()
    ])
    if (currentAgentRun.value) {
      await loadToolCalls(currentAgentRun.value.id)
    }
    parseApprovalDetails()
  } finally {
    loading.value = false
    nextTick(scrollToBottom)
  }
}

async function loadTicket() {
  ticket.value = await getTicketDetail(ticketId.value)
}

async function loadMessages() {
  messages.value = await getTicketMessages(ticketId.value)
}

async function loadAgentRuns() {
  agentRuns.value = await getAgentRuns(ticketId.value)
}

async function loadToolCalls(runId: number) {
  toolCalls.value = await getToolCalls(ticketId.value, runId)
}

async function loadApprovals() {
  approvals.value = await getApprovals(ticketId.value)
}

function parseApprovalDetails() {
  for (const approval of approvals.value) {
    try {
      approvalDetails[approval.id] = JSON.parse(approval.action_details)
    } catch {}
  }
}

async function sendMessage() {
  if (!inputMessage.value.trim()) return
  sending.value = true
  try {
    await sendTicketMessage(ticketId.value, inputMessage.value.trim())
    inputMessage.value = ''
    await loadAllData()
    ElMessage.success('消息已发送，Agent正在处理')
  } catch (e: any) {
    ElMessage.error(e.message || '发送失败')
  } finally {
    sending.value = false
  }
}

async function handleApprove(approvalId: number) {
  try {
    await ElMessageBox.confirm(
      '确认批准此操作？批准后Agent将自动执行对应动作。',
      '确认批准',
      { type: 'warning' }
    )
    await approveAction(ticketId.value, approvalId)
    ElMessage.success('已批准，Agent正在执行')
    await loadAllData()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.message || '操作失败')
    }
  }
}

async function handleReject(approvalId: number) {
  try {
    const { value: reason } = await ElMessageBox.prompt(
      '请输入拒绝原因',
      '拒绝操作',
      { inputPlaceholder: '请说明拒绝原因...' }
    )
    await rejectAction(ticketId.value, approvalId, reason)
    ElMessage.success('已拒绝')
    await loadAllData()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.message || '操作失败')
    }
  }
}

function refreshMessages() {
  loadAllData()
}

function formatMessage(content: string) {
  try {
    return marked.parse(content)
  } catch {
    return content.replace(/\n/g, '<br>')
  }
}

function scrollToBottom() {
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

function senderLabel(type: string) {
  const map: Record<string, string> = { user: '用户', agent: 'AI Agent', system: '系统' }
  return map[type] || type
}

function priorityTagType(p?: string) {
  const map: Record<string, string> = { P0: 'danger', P1: 'danger', P2: 'warning', P3: 'info' }
  return map[p || ''] || 'info'
}
function statusTagType(s?: string) {
  const map: Record<string, string> = {
    open: 'primary', in_progress: 'warning', resolved: 'success',
    escalated: 'warning', closed: 'info'
  }
  return map[s || ''] || 'info'
}
function statusLabel(s?: string) {
  const map: Record<string, string> = {
    open: '待处理', in_progress: '处理中', resolved: '已解决',
    escalated: '已转人工', closed: '已关闭'
  }
  return map[s || ''] || s
}
function envTagType(e?: string) {
  const map: Record<string, string> = { dev: 'info', test: 'warning', prod: 'danger' }
  return map[e || ''] || 'info'
}
function envLabel(e?: string) {
  const map: Record<string, string> = { dev: '开发', test: '测试', prod: '生产' }
  return map[e || ''] || e
}

onMounted(() => {
  loadAllData()
})
</script>

<style scoped lang="scss">
.ticket-detail-page {
  .ticket-info-card {
    margin-bottom: 16px;
  }
  .ticket-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
  }
  .ticket-title {
    font-size: 20px;
    margin-bottom: 8px;
  }
  .ticket-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    .meta-text {
      font-size: 13px;
      color: #909399;
    }
  }
}

.content-layout {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}

.chat-section {
  flex: 1;
  min-width: 0;
}

.side-panel {
  width: 380px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.messages-container {
  max-height: 550px;
  overflow-y: auto;
  padding: 8px 0;
}

.message-item {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;

  &.msg-user {
    flex-direction: row-reverse;
    .message-bubble {
      background: #ecf5ff;
    }
  }
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #f0f2f5;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.message-bubble {
  max-width: 75%;
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px 16px;
}

.message-sender {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
  .message-time {
    margin-left: 12px;
    font-size: 11px;
  }
}

.message-content {
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
  word-break: break-word;

  :deep(h2) { font-size: 16px; margin: 8px 0; }
  :deep(h3) { font-size: 14px; margin: 6px 0; }
  :deep(ul) { padding-left: 20px; margin: 4px 0; }
  :deep(li) { margin: 2px 0; }
}

.input-area {
  margin-top: 16px;
  border-top: 1px solid #ebeef5;
  padding-top: 16px;

  .input-actions {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 8px;
    .tip { font-size: 12px; color: #909399; }
  }
}

.empty-state {
  text-align: center;
  color: #909399;
  padding: 40px 0;
}
.empty-small {
  text-align: center;
  color: #c0c4cc;
  padding: 16px 0;
  font-size: 13px;
}

.panel-card {
  .approval-item {
    padding: 12px;
    background: #fdf6ec;
    border-radius: 6px;
    margin-bottom: 8px;
  }
  .approval-action {
    font-weight: 600;
    margin-bottom: 6px;
  }
  .approval-desc {
    font-size: 13px;
    color: #606266;
    line-height: 1.6;
    p { margin: 2px 0; }
  }
  .approval-actions {
    margin-top: 10px;
    display: flex;
    gap: 8px;
  }

  .tool-call-item {
    padding: 10px;
    border-left: 3px solid #dcdfe6;
    background: #fafafa;
    border-radius: 4px;
    margin-bottom: 8px;
    font-size: 12px;

    &.tool-success { border-left-color: #67c23a; }
    &.tool-failed { border-left-color: #f56c6c; }
    &.tool-pending { border-left-color: #e6a23c; }
  }
  .tool-header {
    display: flex;
    justify-content: space-between;
    margin-bottom: 4px;
  }
  .tool-name { font-weight: 500; }
  .tool-args, .tool-result, .tool-duration {
    color: #606266;
    margin: 2px 0;
    word-break: break-all;
  }

  .detail-item {
    margin-bottom: 12px;
    label {
      display: block;
      font-size: 12px;
      color: #909399;
      margin-bottom: 4px;
    }
    p {
      font-size: 13px;
      line-height: 1.5;
      color: #303133;
      word-break: break-word;
    }
    .error-log {
      font-family: monospace;
      background: #f5f7fa;
      padding: 8px;
      border-radius: 4px;
      font-size: 12px;
    }
  }
}
</style>
