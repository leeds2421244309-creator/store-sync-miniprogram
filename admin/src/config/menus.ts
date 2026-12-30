// 菜单配置
// 关键规则：
// - 菜单仅为前端展示控制，真正的权限校验由后端完成
// - 后台准入仍由任务 2.1 的 decideWebAccess() 控制
// - 菜单项的 roles 字段用于过滤可见性

import type { Role } from '@/types/auth'

export interface MenuItem {
  /** 路由路径（与 vue-router 配置对应） */
  path: string
  /** 菜单标题 */
  title: string
  /** 图标组件名（Element Plus 图标） */
  icon: string
  /** 可见角色（有交集即显示） */
  roles: Role[]
}

/**
 * 菜单配置表。
 *
 * 规则：
 * - provider：完整菜单
 * - brand_admin：仅工作台 + 门店管理 + 任务管理（只读）
 * - provider + brand_admin：按 provider 显示完整菜单
 *
 * 注意：业务页面（品牌管理、门店管理、任务管理）将在后续批次实现，
 * 本批菜单项先建立，路径已预留。
 */
export const MENUS: MenuItem[] = [
  {
    path: '/dashboard',
    title: '工作台',
    icon: 'Odometer',
    roles: ['provider', 'brand_admin'],
  },
  {
    path: '/brands',
    title: '品牌管理',
    icon: 'Goods',
    roles: ['provider'],
  },
  {
    path: '/stores',
    title: '门店管理',
    icon: 'Shop',
    roles: ['provider', 'brand_admin'],
  },
  {
    path: '/tasks',
    title: '任务管理',
    icon: 'List',
    roles: ['provider', 'brand_admin'],
  },
]
