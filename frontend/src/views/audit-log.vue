<template>
  <div class="audit-log-page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>全量审计日志</span>
          <div>
            <el-select v-model="filterType" placeholder="事件类型" clearable style="width: 200px; margin-right: 12px">
              <el-option label="工单创建" value="ticket_created" />
              <el-option label="工单状态变更" value="ticket_status_changed" />
              <el-option label="工单优先级变更" value="ticket_priority_changed" />
              <el-option label="Agent状态变更" value="agent_state_changed" />
              <el-option label="工具调用" value="tool_called" />
              <el-option label="操作执行" value="action_executed" />
              <el-option label="审批通过" value="approval_granted" />
              <el-option label="审批拒绝" value="approval_rejected" />
              <el-option label="Prompt注入检测" value="prompt_injection_detected" />
              <el-option label="安全风险" value="security_risk" />
              <el-option label="用户登录" value="user_login" />
            </el-select>
            <el-button type="primary" @click="fetchLogs">查询</el-button>
          </div>
        </div>
      </template>

      <el-table :data="logs" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="ticket_id" label="工单ID" width="100" />
        <el-table-column label="执行者" width="140">
          <template #default="{ row }">
            <el-tag size="small" :type="row.actor_type === 'user' ? 'primary' : row.actor_type === 'agent' ? 'success' : 'info'">
              {{ actorLabel(row.actor_type) }}
            </el-tag>
            <span v-if="row.actor_id" style="margin-left: 6px">ID: {{ row.actor_id }}</span>
          </template>
        </el-table-column>
        <el-table-column label="事件类型" width="200">
          <template #default="{ row }">
            <el-tag size="small" :type="eventTagType(row.event_type)">
              {{ eventLabel(row.event_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="details" label="详情" min-width="300" show-overflow-tooltip />
        <el-table-column prop="ip_address" label="IP地址" width="140" />
        <el-table-column prop="created_at" label="时间" width="180" />
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchLogs"
          @current-change="fetchLogs"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { getTicketAuditLog } from '@/api/ticket'
// 注意：全量审计需要管理员权限，这里先用工单审计接口做演示
// 实际应该调用 /api/audit 接口

const loading = ref(false)
const logs = ref<any[]>([])
const filterType = ref('')

const pagination = reactive({
  page: 1,
  page_size: 50,
  total: 0
})

async function fetchLogs() {
  loading.value = true
  try {
    // 这里先用工单1的审计做演示，完整实现需要调用全量审计接口
    const res = await getTicketAuditLog(1, {
      page: pagination.page,
      page_size: pagination.page_size
    })
    logs.value = res.items || []
    pagination.total = res.total || 0
  } catch {
    logs.value = []
  } finally {
    loading.value = false
  }
}

function actorLabel(type: string) {
  const map: Record<string, string> = { user: '用户', agent: 'Agent', system: '系统' }
  return map[type] || type
}

function eventLabel(type: string) {
  const map: Record<string, string> = {
    ticket_created: '工单创建',
    ticket_status_changed: '状态变更',
    ticket_priority_changed: '优先级变更',
    agent_state_changed: 'Agent状态变更',
    tool_called: '工具调用',
    action_executed: '操作执行',
    approval_granted: '审批通过',
    approval_rejected: '审批拒绝',
    prompt_injection_detected: 'Prompt注入检测',
    security_risk: '安全风险',
    user_login: '用户登录'
  }
  return map[type] || type
}

function eventTagType(type: string) {
  if (type?.includes('security') || type?.includes('injection')) return 'danger'
  if (type?.includes('approval') || type?.includes('executed')) return 'success'
  if (type?.includes('changed') || type?.includes('called')) return 'warning'
  return 'info'
}

onMounted(() => {
  fetchLogs()
})
</script>

<style scoped lang="scss">
.audit-log-page {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .pagination {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>
