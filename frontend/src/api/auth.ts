import request from '@/utils/request'
import type { LoginResponse, User } from '@/types'

// 登录
export function loginApi(username: string, password: string) {
  const formData = new FormData()
  formData.append('username', username)
  formData.append('password', password)

  return request.post<any, LoginResponse>('/auth/login', formData)
}

// 获取当前用户信息
export function getCurrentUserApi() {
  return request.get<any, User>('/auth/me')
}
