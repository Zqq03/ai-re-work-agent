import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { User } from '@/types'
import { UserRole } from '@/types'
import { loginApi, getCurrentUserApi } from '@/api/auth'

export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('token') || '')
  const userInfo = ref<User | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => userInfo.value?.role === UserRole.ADMIN)
  const isOncall = computed(() =>
    userInfo.value?.role === UserRole.ONCALL_ENGINEER ||
    userInfo.value?.role === UserRole.ADMIN
  )

  // 登录
  async function login(username: string, password: string) {
    const res = await loginApi(username, password)
    token.value = res.access_token
    userInfo.value = res.user
    localStorage.setItem('token', res.access_token)
    localStorage.setItem('user', JSON.stringify(res.user))
    return res
  }

  // 获取用户信息
  async function fetchUserInfo() {
    if (!token.value) return null
    try {
      const user = await getCurrentUserApi()
      userInfo.value = user
      return user
    } catch (e) {
      logout()
      throw e
    }
  }

  // 登出
  function logout() {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('user')
  }

  // 初始化本地存储的用户信息
  function initFromStorage() {
    const userStr = localStorage.getItem('user')
    if (userStr) {
      try {
        userInfo.value = JSON.parse(userStr)
      } catch {}
    }
  }

  return {
    token,
    userInfo,
    isLoggedIn,
    isAdmin,
    isOncall,
    login,
    fetchUserInfo,
    logout,
    initFromStorage
  }
})
