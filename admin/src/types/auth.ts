// StoreSync 认证相关类型定义
// 依据：backend/app/schemas/auth.py 实际字段

/** 已知后端角色编码 */
export type RoleCode = 'provider' | 'brand_admin' | 'store_user'

/**
 * 角色编码（运行时可能接收未知字符串）。
 *
 * 后端 /auth/me 的 roles 直接来自数据库 Role.role_code 字段，
 * 无 Pydantic 枚举约束。若未来数据库新增未知角色，后端会原样返回字符串。
 * 因此前端类型设计为：已知角色用 RoleCode，未知角色用 string 兜底。
 * 权限判断（isWebAllowed）仍严格精确匹配，未知角色一律拒绝。
 */
export type Role = RoleCode | (string & {})

/** web-login 响应 data 结构（对应后端 LoginResponse） */
export interface LoginResponse {
  /** JWT access token */
  access_token: string
  /** token 类型，固定 "bearer" */
  token_type: string
  /** 用户 ID */
  user_id: number
  /** 用户名 */
  username: string
  /** 昵称 */
  nickname: string
  /** 角色编码列表（来自 login 响应，仅作缓存，授权以 /auth/me 为准） */
  roles: Role[]
}

/** /auth/me 响应 data 结构（对应后端 MeResponse） */
export interface UserProfile {
  user_id: number
  username: string
  nickname: string
  phone: string | null
  /** 实时角色（来自数据库，唯一授权依据）。可能含未知字符串，权限判断时严格过滤 */
  roles: Role[]
}

/** 后端统一响应包装 */
export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}
