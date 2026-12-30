import { defineStore } from 'pinia'
import { ref } from 'vue'
import { fetchMe } from '@/api/auth'
import type { Role, UserProfile } from '@/types/auth'
import { decideWebAccess } from '@/utils/permission'

// 用户态 store
// 关键规则：
// - login 响应的 roles 仅作缓存
// - 真正的权限判断依据是 /auth/me 返回的实时 roles
// - 页面刷新时必须调 fetchProfile() 重新验证

export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('token') || '')
  const user_id = ref<number | null>(localStorage.getItem('user_id') ? Number(localStorage.getItem('user_id')) : null)
  const username = ref<string>(localStorage.getItem('username') || '')
  const nickname = ref<string>(localStorage.getItem('nickname') || '')
  // roles 仅作展示缓存，授权以 /auth/me 为准
  const roles = ref<Role[]>(JSON.parse(localStorage.getItem('roles') || '[]'))
  // profile 已验证标志：/auth/me 成功后置 true
  const profileLoaded = ref<boolean>(false)

  /** 保存登录态（login 成功后调用） */
  function setLogin(payload: { access_token: string; user_id: number; username: string; nickname: string; roles: Role[] }) {
    token.value = payload.access_token
    user_id.value = payload.user_id
    username.value = payload.username
    nickname.value = payload.nickname
    roles.value = payload.roles
    localStorage.setItem('token', payload.access_token)
    localStorage.setItem('user_id', String(payload.user_id))
    localStorage.setItem('username', payload.username)
    localStorage.setItem('nickname', payload.nickname)
    localStorage.setItem('roles', JSON.stringify(payload.roles))
  }

  /** 用 /auth/me 实时数据更新用户信息 */
  function applyProfile(profile: UserProfile) {
    user_id.value = profile.user_id
    username.value = profile.username
    nickname.value = profile.nickname
    roles.value = profile.roles
    localStorage.setItem('user_id', String(profile.user_id))
    localStorage.setItem('username', profile.username)
    localStorage.setItem('nickname', profile.nickname)
    localStorage.setItem('roles', JSON.stringify(profile.roles))
    profileLoaded.value = true
  }

  /**
   * 拉取 /auth/me 实时用户信息。
   * 在路由守卫中调用：token 存在但 profileLoaded=false 时必须调用。
   *
   * @returns 决策结果（用于路由守卫判断是否放行）
   */
  async function fetchProfile(): Promise<ReturnType<typeof decideWebAccess>> {
    if (!token.value) {
      return decideWebAccess(null)
    }
    try {
      const profile = await fetchMe()
      applyProfile(profile)
      return decideWebAccess(profile.roles)
    } catch {
      // /auth/me 失败（401）：request.ts 已清登录态跳 /login
      // 此处返回拒绝决策，调用方据此阻止放行
      return { allowed: false, reason: 'no_token' }
    }
  }

  /** 退出登录 */
  function logout() {
    token.value = ''
    user_id.value = null
    username.value = ''
    nickname.value = ''
    roles.value = []
    profileLoaded.value = false
    localStorage.removeItem('token')
    localStorage.removeItem('user_id')
    localStorage.removeItem('username')
    localStorage.removeItem('nickname')
    localStorage.removeItem('roles')
  }

  return { token, user_id, username, nickname, roles, profileLoaded, setLogin, applyProfile, fetchProfile, logout }
})
