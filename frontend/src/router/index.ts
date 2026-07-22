import { createRouter, createWebHistory, RouteRecordRaw } from 'vue-router'
import { useUserStore } from '@/stores/user'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/login.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/',
    component: () => import('@/views/layout.vue'),
    redirect: '/tickets',
    meta: { requiresAuth: true },
    children: [
      {
        path: 'tickets',
        name: 'TicketList',
        component: () => import('@/views/ticket-list.vue'),
        meta: { title: '工单列表' }
      },
      {
        path: 'tickets/:id',
        name: 'TicketDetail',
        component: () => import('@/views/ticket-detail.vue'),
        meta: { title: '工单详情' }
      },
      {
        path: 'audit',
        name: 'AuditLog',
        component: () => import('@/views/audit-log.vue'),
        meta: { title: '审计日志', requiresAdmin: true }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const userStore = useUserStore()
  userStore.initFromStorage()

  if (to.meta.requiresAuth !== false && !userStore.isLoggedIn) {
    next({ path: '/login', query: { redirect: to.fullPath } })
    return
  }

  if (to.meta.requiresAdmin && !userStore.isAdmin) {
    next({ path: '/tickets' })
    return
  }

  next()
})

export default router
