import axios, { type AxiosInstance, type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

// 后端统一响应格式：{ code, message, data }，HTTP 状态码恒 200
interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

const instance: AxiosInstance = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
})

// 并发 401 防抖标志：避免多个并发请求 401 时重复跳 /login
let isRedirecting = false

// 登录接口路径（错误密码时不触发全局退出跳转）
const LOGIN_PATH = '/auth/web-login'

// 请求拦截器：自动带 token
instance.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 清理登录态并跳转 /login（带防抖）
function clearAuthAndRedirect() {
  if (isRedirecting) return
  isRedirecting = true
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  localStorage.removeItem('nickname')
  localStorage.removeItem('user_id')
  localStorage.removeItem('roles')
  ElMessage.error('登录已过期，请重新登录')
  window.location.href = '/login'
}

// 响应拦截器：按 body.code 判断，而非 HTTP 状态码
instance.interceptors.response.use(
  (response) => {
    const body = response.data as ApiResponse
    if (body.code === 200) {
      return body.data
    }
    // 401 分类处理
    if (body.code === 401) {
      // 登录接口失败：仅提示错误，不触发全局退出（此时本来就没有有效会话）
      if (response.config.url && response.config.url.includes(LOGIN_PATH)) {
        ElMessage.error(body.message || '用户名或密码错误')
        return Promise.reject(new Error(body.message))
      }
      // /auth/me 或其他已认证接口 401：清登录态跳 /login
      clearAuthAndRedirect()
      return Promise.reject(new Error(body.message))
    }
    // 403 业务权限错误：保留登录态，仅提示
    if (body.code === 403) {
      ElMessage.error(body.message || '无权限执行此操作')
      return Promise.reject(new Error(body.message))
    }
    // 其他业务错误：仅提示
    ElMessage.error(body.message || '请求失败')
    return Promise.reject(new Error(body.message))
  },
  (error) => {
    // HTTP 状态码层面的错误
    const status = error?.response?.status
    const url = error?.config?.url || ''
    // HTTP 401：token 无效或过期
    if (status === 401) {
      // 登录接口 HTTP 401：不触发全局退出
      if (url.includes(LOGIN_PATH)) {
        ElMessage.error(error?.response?.data?.message || '用户名或密码错误')
        return Promise.reject(error)
      }
      clearAuthAndRedirect()
      return Promise.reject(error)
    }
    // HTTP 403：后端拒绝访问，保留登录态
    if (status === 403) {
      ElMessage.error(error?.response?.data?.message || '无权限执行此操作')
      return Promise.reject(error)
    }
    // 普通网络错误：不清登录态
    ElMessage.error(error?.message || '网络错误，请稍后重试')
    return Promise.reject(error)
  },
)

// 封装为返回 data 的薄客户端
export const http = {
  request<T = unknown>(config: AxiosRequestConfig): Promise<T> {
    return instance.request<unknown, T>(config)
  },
  get<T = unknown>(url: string, params?: Record<string, unknown>): Promise<T> {
    return instance.get<unknown, T>(url, { params })
  },
  post<T = unknown>(url: string, data?: unknown): Promise<T> {
    return instance.post<unknown, T>(url, data)
  },
  put<T = unknown>(url: string, data?: unknown): Promise<T> {
    return instance.put<unknown, T>(url, data)
  },
  delete<T = unknown>(url: string): Promise<T> {
    return instance.delete<unknown, T>(url)
  },
}

export default http
