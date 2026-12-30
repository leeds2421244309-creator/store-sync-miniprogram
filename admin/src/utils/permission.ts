// StoreSync 权限判断工具
// 严格遵循 FE-3-2 v3 要求 + 本批补充指令：
// 仅允许三种角色组合进入 Web 后台，其他一律拒绝。
// 禁止"包含 provider 就放行"的宽松判断。

import type { Role } from '@/types/auth'

/**
 * 允许进入 Web 后台的角色组合（精确匹配）
 * - ['provider']：服务商
 * - ['brand_admin']：品牌管理员
 * - ['provider', 'brand_admin']：服务商兼品牌管理员（按 provider 权限）
 *
 * 其他所有组合（含 store_user、无角色、未知角色、未明确组合）默认拒绝。
 */
const ALLOWED_COMBINATIONS: Role[][] = [
  ['provider'],
  ['brand_admin'],
  ['provider', 'brand_admin'],
]

/**
 * 判断用户是否可进入 Web 后台。
 * 采用精确匹配：roles 数组必须与 ALLOWED_COMBINATIONS 中某项完全一致。
 * 含未知字符串时，因无法精确匹配，一律返回 false。
 *
 * @param roles 来自 /auth/me 的实时角色数组（可能含未知字符串）
 * @returns true 允许进入 Web 后台
 */
export function isWebAllowed(roles: Role[]): boolean {
  if (!Array.isArray(roles) || roles.length === 0) {
    return false
  }
  // 规范化排序后比较，避免 ['brand_admin','provider'] 与 ['provider','brand_admin'] 误判
  const normalized = [...roles].sort()
  return ALLOWED_COMBINATIONS.some((allowed) => {
    const sorted = [...allowed].sort()
    if (sorted.length !== normalized.length) return false
    return sorted.every((r, i) => r === normalized[i])
  })
}

/**
 * 判断用户是否为 provider（用于菜单/按钮级权限）。
 * 仅当 roles 含 provider 时返回 true。
 * 注意：此函数只用于界面展示，不得单独作为后台准入依据。
 */
export function isProvider(roles: Role[]): boolean {
  return roles.includes('provider' as Role)
}

/**
 * 判断用户是否为 brand_admin（用于菜单/按钮级权限）。
 * 注意：此函数只用于界面展示，不得单独作为后台准入依据。
 */
export function isBrandAdmin(roles: Role[]): boolean {
  return roles.includes('brand_admin' as Role)
}

/**
 * 判断用户是否仅为 brand_admin（无 provider）。
 * 用于 brand_admin 只读菜单的判断。
 */
export function isBrandAdminOnly(roles: Role[]): boolean {
  return roles.includes('brand_admin' as Role) && !roles.includes('provider' as Role)
}

/**
 * 角色组合分类结果
 */
export type AccessDecision =
  | { allowed: true; kind: 'provider' | 'brand_admin' | 'provider_brand_admin' }
  | { allowed: false; reason: 'no_token' | 'no_role' | 'store_user_only' | 'brand_admin_store_user' | 'unknown_combination' }

/**
 * 综合判断用户访问 Web 后台的决策结果。
 * 用于登录后路由跳转逻辑。
 * 这是后台准入的唯一判断入口。
 */
export function decideWebAccess(roles: Role[] | null): AccessDecision {
  if (!roles) {
    return { allowed: false, reason: 'no_token' }
  }
  if (roles.length === 0) {
    return { allowed: false, reason: 'no_role' }
  }
  // 精确匹配允许的组合
  if (roles.length === 1 && roles[0] === 'provider') {
    return { allowed: true, kind: 'provider' }
  }
  if (roles.length === 1 && roles[0] === 'brand_admin') {
    return { allowed: true, kind: 'brand_admin' }
  }
  if (
    roles.length === 2 &&
    roles.includes('provider' as Role) &&
    roles.includes('brand_admin' as Role)
  ) {
    return { allowed: true, kind: 'provider_brand_admin' }
  }
  // 拒绝的组合分类
  if (roles.length === 1 && roles[0] === 'store_user') {
    return { allowed: false, reason: 'store_user_only' }
  }
  if (
    roles.length === 2 &&
    roles.includes('brand_admin' as Role) &&
    roles.includes('store_user' as Role)
  ) {
    return { allowed: false, reason: 'brand_admin_store_user' }
  }
  return { allowed: false, reason: 'unknown_combination' }
}
