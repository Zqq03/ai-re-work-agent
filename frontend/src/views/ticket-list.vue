<template>
  <div class="ticket-list-page">
    <!-- 筛选栏 -->
    <el-card class="filter-card">
      <el-form :inline="true" :model="filters" @submit.prevent>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 140px">
            <el-option label="待处理" value="open" />
            <el-option label="处理中" value="in_progress" />
            <el-option label="已解决" value="resolved" />
            <el-option label="已转人工" value="escalated" />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="filters.priority" placeholder="全部" clearable style="width: 100px">
            <el-option label="P0" value="P0" />
            <el-option label="P1" value="P1" />
            <el-option label="P2" value="P2" />
            <el-option label="P3" value="P3" />
          </el-select>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="filters.category" placeholder="全部" clearable style="width: 140px">
            <el-option label="接口错误" value="接口错误" />
            <el-option label="服务不可用" value="服务不可用" />
            <el-option label="发布失败" value="发布失败" />
            <el-option label="权限问题" value="权限问题" />
            <el-option label="使用咨询" value="使用咨询" />
          </el-select>
        </el-form-item>
        <el-form-item label="系统">
          <el-input v-model="filters.system" placeholder="搜索系统名" clearable style="width: 160px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchTickets">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 操作栏 -->
    <div class="action-bar">
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon>
        新建工单
      </el-button>
    </div>

    <!-- 工单表格 -->
    <el-card>
      <el-table :data="tickets" v-loading="loading" stripe @row-click="goToDetail">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="system" label="所属系统" width="140" />
        <el-table-column label="环境" width="100">
          <template #default="{ row }">
            <el-tag :type="envTagType(row.environment)" size="small">
              {{ envLabel(row.environment) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="优先级" width="100">
          <template #default="{ row }">
            <el-tag :type="priorityTagType(row.priority)" size="small">
              {{ row.priority }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="120" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click.stop="goToDetail(row)">查看</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchTickets"
          @current-change="fetchTickets"
        />
      </div>
    </el-card>

    <!-- 新建工单弹窗 -->
    <el-dialog v-model="showCreateDialog" title="新建工单" width="600px">
      <el-form :model="createForm" :rules="createRules" ref="createFormRef" label-width="100px">
        <el-form-item label="问题标题" prop="title">
          <el-input v-model="createForm.title" placeholder="简要描述问题" />
        </el-form-item>
        <el-form-item label="所属系统" prop="system">
          <el-input v-model="createForm.system" placeholder="如 order-service" />
        </el-form-item>
        <el-form-item label="环境" prop="environment">
          <el-select v-model="createForm.environment" style="width: 100%">
            <el-option label="开发环境" value="dev" />
            <el-option label="测试环境" value="test" />
            <el-option label="生产环境" value="prod" />
          </el-select>
        </el-form-item>
        <el-form-item label="问题描述" prop="description">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="5"
            placeholder="详细描述遇到的问题，包含报错信息、request id、发生时间等"
          />
        </el-form-item>
        <el-form-item label="已尝试操作">
          <el-input
            v-model="createForm.tried_steps"
            type="textarea"
            :rows="3"
            placeholder="已经做过哪些排查操作"
          />
        </el-form-item>
        <el-form-item label="错误日志">
          <el-input
            v-model="createForm.error_log"
            type="textarea"
            :rows="3"
            placeholder="粘贴相关错误日志（自动脱敏）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleCreate">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance } from 'element-plus'
import { getTicketList, createTicket } from '@/api/ticket'
import type { Ticket, TicketCreateForm, Environment } from '@/types'
import { Environment as EnvEnum } from '@/types'

const router = useRouter()

const loading = ref(false)
const tickets = ref<Ticket[]>([])
const filters = reactive({
  status: '',
  priority: '',
  category: '',
  system: ''
})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

// 新建工单
const showCreateDialog = ref(false)
const submitting = ref(false)
const createFormRef = ref<FormInstance>()
const createForm = reactive<TicketCreateForm>({
  title: '',
  description: '',
  system: '',
  environment: EnvEnum.TEST,
  tried_steps: '',
  error_log: ''
})

const createRules = {
  title: [{ required: true, message: '请输入问题标题', trigger: 'blur' }],
  system: [{ required: true, message: '请输入所属系统', trigger: 'blur' }],
  environment: [{ required: true, message: '请选择环境', trigger: 'change' }],
  description: [{ required: true, message: '请输入问题描述', trigger: 'blur', min: 10 }]
}

async function fetchTickets() {
  loading.value = true
  try {
    const res = await getTicketList({
      ...filters,
      page: pagination.page,
      page_size: pagination.page_size
    })
    tickets.value = res.items
    pagination.total = res.total
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.status = ''
  filters.priority = ''
  filters.category = ''
  filters.system = ''
  pagination.page = 1
  fetchTickets()
}

function goToDetail(row: Ticket) {
  router.push(`/tickets/${row.id}`)
}

async function handleCreate() {
  if (!createFormRef.value) return
  await createFormRef.value.validate()

  submitting.value = true
  try {
    const ticket = await createTicket(createForm)
    ElMessage.success('工单创建成功，Agent正在分析')
    showCreateDialog.value = false
    router.push(`/tickets/${ticket.id}`)
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    submitting.value = false
  }
}

// 标签辅助函数
function envTagType(env: string) {
  const map: Record<string, string> = { dev: 'info', test: 'warning', prod: 'danger' }
  return map[env] || 'info'
}
function envLabel(env: string) {
  const map: Record<string, string> = { dev: '开发', test: '测试', prod: '生产' }
  return map[env] || env
}
function priorityTagType(p: string) {
  const map: Record<string, string> = { P0: 'danger', P1: 'danger', P2: 'warning', P3: 'info' }
  return map[p] || 'info'
}
function statusTagType(s: string) {
  const map: Record<string, string> = {
    open: 'primary',
    in_progress: 'warning',
    resolved: 'success',
    escalated: 'warning',
    closed: 'info'
  }
  return map[s] || 'info'
}
function statusLabel(s: string) {
  const map: Record<string, string> = {
    open: '待处理',
    in_progress: '处理中',
    resolved: '已解决',
    escalated: '已转人工',
    closed: '已关闭'
  }
  return map[s] || s
}

onMounted(() => {
  fetchTickets()
})
</script>

<style scoped lang="scss">
.ticket-list-page {
  .filter-card {
    margin-bottom: 16px;
  }
  .action-bar {
    margin-bottom: 16px;
  }
  .pagination {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>
