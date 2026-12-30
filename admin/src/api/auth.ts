// 认证相关 API 封装
// 依据：backend/app/api/v1/auth.py 实际接口

import http from './request'
import type { LoginResponse, UserProfile } from '@/types/auth'

/**
 * Web 后台账号密码登录。
 * POST /api/v1/auth/web-login
 *
 * 注意：此接口失败时（密码错误），拦截器不应触发全局退出跳转。
 * request.ts 已对 /auth/web-login 路径做特殊处理。
 */
export function webLogin(username: string, password: string) {
  return http.post<LoginResponse>('/auth/web-login', { username, password })
}

/**
 * 获取当前登录用户信息（实时角色来源）。
 * GET /api/v1/auth/me
 *
 * 登录后必须调用此接口，用返回的 roles 做权限判断。
 * login 响应的 roles 仅作缓存。
 */
export function fetchMe() {
  return http.get<UserProfile>('/auth/me')
}
