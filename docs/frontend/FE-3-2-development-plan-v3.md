# StoreSync FE-3-2：Web 管理后台基础框架与认证系统开发策划（v3 终版）

> 修订日期：2026-12-30
> 本版基于 v2（`docs/frontend/FE-3-2-development-plan-v2.md`）修订，v1/v2 均保留不覆盖
> 修订范围：仅策划文档，不含代码实现
> 上游依据：v2 全部结论 + 本轮六项修订指令

---

## 第一章：v2 → v3 修订差异

| 维度 | v2 | v3 | 修订原因 |
|---|---|---|---|
| 测试账号 | "确认 admin/admin123 存在" | **降级为"seed.py 定义了该账号，实际需登录验证"** | seed 脚本 ≠ 数据库已有数据 |
| 401/403 验收 | "无 Token 访问 → /403"（错误） | **修正为：无 Token → /login；无权限访问业务资源 → /403** | 原描述混淆了未登录与无权限 |
| 401 识别 | 只考虑 HTTP 401 | **同时识别 HTTP 401 与 HTTP 200 + body.code=401** | 后端统一响应约定 |
| brand_admin 门店修改 | "Q1 与后端冲突，改为只读"（越权改规则） | **保留 Q1 原规则（brand_admin 可改门店）；FE-3-2 不实现；FE-3-3 后端补接口** | 不得擅自改业务规则 |
| 多角色权限 | 6 种组合 | **6 种组合 + 未明确组合默认拒绝** | 防止"有 provider 就放行"扩大权限 |
| roles 缓存 | "roles 仅作缓存" | **明确：/auth/me 返回成功前不放行业务页面；刷新/重启必调 /auth/me** | 强化实时性 |

---

## 第二章：六项修订结果

### 2.1 测试账号真实性

**v2 问题**：直接认定 admin/admin123 存在于数据库。

**v3 修订**：
- [seed.py L17-22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/scripts/seed.py#L17-L22) **定义了** `admin/admin123`（provider 角色）的创建逻辑。
- **实际数据库中是否存在该账号，需要在开发环境通过登录验证**。
- 本批不执行 seed、不修改数据库、不创建账号、不重置账号。
- 不打印密码、Token、Secret。
- 若登录验证发现账号不存在，**暂停真实登录验收**，报告原因，由用户决定是否执行 seed。

**验收原则**：
- 用 admin/admin123 调 `/auth/web-login` → 若返回 200，则账号存在。
- 若返回 401"用户名或密码错误" → 账号不存在或密码不符 → 暂停，不擅自 seed。

### 2.2 修正 401 / 403 验收标准

**v2 问题**：原"无 Token 访问 → /403"描述错误。

**v3 修订**：区分 5 种场景：

| 场景 | 预期处理 |
|---|---|
| 未登录访问后台路由 | 跳 /login |
| Token 无效或过期 | 清登录态，跳 /login |
| 已登录但无后台访问权限（roles 不含 provider/brand_admin） | 清登录态 + 提示"请使用微信小程序"或"无权限" |
| 已登录访问无权限业务资源（后端返回 403） | **保留登录态**，展示无权限提示（不跳页） |
| 普通业务错误 | 展示错误提示，不清理登录态 |

**/403 路由使用规则**：
- `/403` 页面用于"已登录但访问了无权限的业务路由"（如 store_user 拿到 token 后访问 /dashboard）。
- **未登录不跳 /403**，未登录一律跳 /login。
- 后端返回 403 的业务接口（如 brand_admin 尝试 POST），前端用 ElMessage 提示，不跳 /403 页面（因为用户已在某页面上）。

### 2.3 兼容 HTTP 200 + body.code=401

**v2 问题**：只考虑了 HTTP 401。

**v3 修订**：请求封装必须同时识别两种认证失效信号：
1. **HTTP 状态码 401**（FastAPI 直接返回）
2. **HTTP 200 + body.code === 401**（业务层认证失败）

**两者都触发认证失效处理**：清 token + 跳 /login。

**但必须排除 `/auth/web-login`**：
- 错误密码时 body.code=401 → 只 ElMessage 提示"用户名或密码错误"
- **不触发全局退出跳转**
- **不误删已有有效会话**（此时本来就没有有效会话）

**其他场景处理**：

| 接口 | 401 处理 |
|---|---|
| `/auth/web-login` | 仅提示错误，不跳页 |
| `/auth/me` | 清 token + 跳 /login（token 已失效） |
| 其他业务接口 | 清 token + 跳 /login（带 isRedirecting 防抖） |

**并发 401 防抖**：保留 `isRedirecting` 模块级标志，确保多个并发 401 只跳一次 /login。

### 2.4 保留 brand_admin 原有业务规则

**v2 问题**：擅自把 Q1 改为"brand_admin 门店只读"。

**v3 修订**：
- **保留 Q1 原规则**：brand_admin 可以修改所属品牌下的门店资料。
- **当前后端现实**：stores.py 无门店更新接口，web_guard 拒绝 brand_admin 写操作。
- **本批（FE-3-2）处理**：不实现门店编辑功能（菜单按 Q-2.1 显示门店管理，但页面只读占位）。
- **FE-3-3 必须完成**：
  1. 后端新增 `PUT /stores/{id}` 门店更新接口。
  2. 后端调整 web_guard 或新增独立守卫，放行 brand_admin 对门店更新接口的写操作。
  3. 后端 brand_scope 强制校验该门店属于 brand_admin 的品牌。
  4. 前端实现门店编辑表单。
- **本次仅记录技术限制，不修改后端代码**。

### 2.5 多角色权限补充

**保留已确认 6 种组合**：

| 角色组合 | Web 后台访问 |
|---|---|
| provider | ✅ 允许，按 provider 权限 |
| brand_admin | ✅ 允许，按 brand_admin 权限 |
| store_user | ❌ 拒绝 |
| provider + brand_admin | ✅ 允许，按 provider 权限 |
| brand_admin + store_user | ❌ 拒绝 |
| 无角色 | ❌ 拒绝 |

**v3 新增**：
- **未明确的其他角色组合，默认拒绝**。
- **不得通过"存在 provider 就放行"的规则擅自扩大权限**。
- 判断逻辑：
  ```
  if roles === ['provider']: 放行 provider 权限
  elif roles === ['brand_admin']: 放行 brand_admin 只读权限
  elif 包含 'provider' 且 不含 'store_user': 按 provider 权限
  elif 包含 'brand_admin' 且 不含 'provider' 且 不含 'store_user': 按 brand_admin 权限
  else: 拒绝
  ```

### 2.6 roles 缓存规则

**v3 明确**：

| 项 | 规则 |
|---|---|
| access_token | 可以持久化到 localStorage |
| roles | **仅作展示缓存，不能作为授权依据** |
| 登录后 | **必须调 /auth/me**，用 me.roles 做权限判断 |
| 页面刷新 | **必须重新调 /auth/me** |
| 应用重启 | **必须重新调 /auth/me** |
| /auth/me 返回成功前 | **不得放行到需要权限的业务页面**（显示 loading） |
| /auth/me 失败 | 清登录态 + 跳 /login |
| 唯一权限依据 | **后端实时角色（/auth/me 返回的 roles）** |

---

## 第三章：四项产品规则确认结果（保留 v2）

### Q-2.1：brand_admin 菜单
显示：工作台、门店管理、任务管理（只读）。
不显示：品牌编辑、任务模板创建、任务发布、提交审核。

### Q-2.2：store_user 登录 Web 后台
拒绝进入，提示使用微信小程序，清登录态。

### Q-2.3：无角色用户
登录页可访问，但登录后 /auth/me 返回空 roles → 拒绝进入 dashboard。

### Q-2.4：退出登录
后端无 logout 接口。前端清 localStorage + Pinia store → 跳 /login。不新增后端接口。

---

## 第四章：最终文件清单（保留 v2）

### 4.1 新增文件

| 文件路径 | 用途 |
|---|---|
| `src/api/auth.ts` | 封装 login()、fetchMe() |
| `src/types/auth.ts` | LoginResponse、UserProfile 类型 |
| `src/utils/permission.ts` | isWebAllowed(roles)、hasProvider()、hasBrandAdmin() |
| `src/config/menus.ts` | 菜单配置（按 roles 过滤） |
| `src/views/error/403.vue` | 无权限页 |

### 4.2 修改文件

| 文件路径 | 修改内容 |
|---|---|
| `src/views/login/index.vue` | 接入 /auth/web-login → 调 /auth/me → 按 me.roles 判断 |
| `src/stores/user.ts` | 扩展字段；fetchProfile()；roles 仅作缓存 |
| `src/router/index.ts` | meta.roles；守卫按多角色规则；刷新时调 /auth/me |
| `src/api/request.ts` | 401 分类处理；isRedirecting 防抖；识别 HTTP 401 与 body.code=401 |
| `src/layouts/index.vue` | 菜单按 roles 过滤；用户下拉；面包屑；折叠 |

### 4.3 不修改文件

`backend/**`、`miniprogram/**`、`package.json`、`vite.config.ts`、`main.ts`

---

## 第五章：实施顺序（保留 v2）

| 任务 | 内容 |
|---|---|
| 2.1 | 类型定义 + 权限工具 |
| 2.2 | auth API 封装 |
| 2.3 | user store 扩展（fetchProfile 调 /auth/me） |
| 2.4 | 登录页接入（login → me → 权限判断） |
| 2.5 | 路由守卫（多角色规则 + /403 页面） |
| 2.6 | 布局完善（菜单过滤 + 401 防抖） |

---

## 第六章：测试验收标准（v3 修订）

| 编号 | 验收项 | 验证方法 |
|---|---|---|
| 2.1 | 权限工具正确 | `isWebAllowed(['provider'])`=true；`isWebAllowed(['store_user'])`=false；`isWebAllowed(['brand_admin','store_user'])`=false |
| 2.2 | auth API 可调 | login('admin','admin123') 返回 Promise |
| 2.3 | roles 来自 /auth/me | Network 面板确认登录后调用了 /auth/me |
| 2.4 | 登录成功 | admin/admin123 → 跳 /dashboard |
| 2.4 | 密码错误 | 错误密码 → ElMessage 提示，**不跳 /login** |
| 2.4 | 账号不存在 | 若 admin/admin123 登录返回 401 → **暂停验收**，报告 |
| 2.5 | 未登录拦截 | 清 localStorage → 访问 /dashboard → **跳 /login**（非 /403） |
| 2.5 | 无权限访问业务路由 | 用 store_user token 访问 /dashboard → **跳 /403** |
| 2.5 | 后端 403 业务错误 | 在 dashboard 页触发后端 403 → ElMessage 提示，**不跳页** |
| 2.5 | 刷新恢复 | 登录后刷新 → 调 /auth/me → 仍在 /dashboard |
| 2.6 | 菜单过滤 | admin（provider）看到全部菜单 |
| 2.6 | 退出登录 | 点退出 → 清 localStorage → 跳 /login |
| 2.6 | 401 防抖 | 多个并发 401 → 只跳一次 /login |
| 2.6 | body.code=401 识别 | 模拟 HTTP 200 + body.code=401 → 清登录态跳 /login |

---

## 第七章：未解决风险

| 风险 | 状态 | 处理时机 |
|---|---|---|
| admin/admin123 账号实际是否存在 | **未验证** | 开发环境登录验证 |
| brand_admin 门店更新接口缺失 | **待补** | FE-3-3 后端补接口 |
| 无 brand_admin 测试账号 | 待创建 | FE-3-3 通过 SQL |
| JWT 24 小时过期无 refresh | 可接受 | 后续按需调后端配置 |
| 多标签页退出同步 | 靠 401 被动同步 | 可接受 |

---

## 附：实际检查的后端文件

- [backend/app/api/v1/auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py)
- [backend/app/schemas/auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/auth.py)
- [backend/app/services/auth_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py)
- [backend/app/api/v1/stores.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py)
- [backend/app/core/permissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py)
- [backend/scripts/seed.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/scripts/seed.py)

---

**本 v3 策划文档已生成，未修改任何代码、数据库。等待人工审核后，方可进入 FE-3-2 正式开发。**
