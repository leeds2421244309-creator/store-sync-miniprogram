# StoreSync FE-3-2：Web 管理后台基础框架与认证系统开发策划

> 策划日期：2026-12-30
> 策划范围：模块 A 登录系统 / B 后台布局 / C 动态菜单与路由权限 / D 用户信息与退出 / E 登录状态持久化与异常处理
> 执行边界：本文档为纯策划，不含任何代码实现。未经人工审核不得进入开发阶段。
> 上游依据：FE-3-1 已验收通过、后端 R1-R10 已完成、Q1-Q5 业务规则已确认

---

## 第一章：当前工程检查结果

### 1.1 现有文件结构（FE-3-1 交付）

```
admin/
├── index.html
├── package.json
├── vite.config.ts            # 含 /api 代理、@ 别名
├── tsconfig.json
├── tsconfig.node.json
├── README.md
└── src/
    ├── main.ts               # 注册 Pinia/Router/ElementPlus/图标
    ├── App.vue               # <router-view />
    ├── env.d.ts
    ├── api/
    │   └── request.ts        # Axios 封装：baseURL=/api/v1、token 注入、按 body.code 判断、401 跳登录
    ├── assets/               # 空
    ├── components/           # 空
    ├── layouts/
    │   └── index.vue         # 侧边栏 + 顶栏 + 内容区（基础版）
    ├── router/
    │   └── index.ts          # /login、/dashboard，简单守卫
    ├── stores/
    │   └── user.ts           # token/username/roles + setLogin/logout
    ├── types/                # 空
    ├── utils/                # 空
    └── views/
        ├── login/index.vue   # 占位页（不调真实接口）
        └── dashboard/index.vue  # 占位页（Element Plus 渲染验证）
```

### 1.2 可复用代码

| 文件 | 复用方式 |
|---|---|
| [api/request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts) | 直接复用。baseURL、token 注入、按 body.code 判断、401 跳登录已实现。仅需补充 401 防抖（见模块 E） |
| [stores/user.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/stores/user.ts) | 复用骨架。需扩展 user_id/nickname/phone 字段，增加 fetchProfile 动作 |
| [router/index.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/router/index.ts) | 复用守卫骨架。需扩展 meta.roles 权限校验 |
| [layouts/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/layouts/index.vue) | 复用结构。需补菜单折叠、用户下拉、面包屑 |
| [main.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/main.ts) | 直接复用 |

### 1.3 需要修改的文件

| 文件 | 修改原因 |
|---|---|
| [views/login/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/views/login/index.vue) | 接入真实 `/auth/web-login`，表单校验、Loading、错误提示 |
| [router/index.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/router/index.ts) | 扩展 meta.roles，守卫增加权限校验 |
| [stores/user.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/stores/user.ts) | 扩展字段（user_id/nickname/phone），增加 fetchProfile、hasRole 辅助 |
| [api/request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts) | 401 防抖（避免连续请求重复跳登录） |
| [layouts/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/layouts/index.vue) | 菜单折叠、用户下拉、面包屑、动态菜单 |

### 1.4 需要新增的文件

| 文件 | 用途 |
|---|---|
| `src/api/auth.ts` | 封装 login、fetchMe 接口调用 |
| `src/types/auth.ts` | LoginResponse、UserProfile 类型定义 |
| `src/utils/permission.ts` | hasRole、hasAnyRole 等角色判断工具 |
| `src/config/menus.ts` | 菜单配置（按角色过滤） |
| `src/views/error/403.vue` | 无权限页面 |
| `src/views/error/404.vue` | 未找到页面（可选） |

### 1.5 现有代码问题

| 问题 | 位置 | 影响 |
|---|---|---|
| 登录页是占位，不调真实接口 | [views/login/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/views/login/index.vue) | 无法登录 |
| 路由守卫只检查 token 存在，不检查角色 | [router/index.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/router/index.ts) L32-37 | store_user 拿到 token 也能进后台（虽然后端 web_guard 会拒绝，但前端应提前拦截） |
| 401 跳转无防抖 | [api/request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts) L38-44 | 多个并发请求 401 时会多次跳 /login |
| user store 无 user_id/nickname/phone | [stores/user.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/stores/user.ts) | 顶部栏无法显示完整用户信息 |
| 菜单硬编码只有工作台 | [layouts/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/layouts/index.vue) L13-22 | 无法按角色动态显示 |

---

## 第二章：后端接口审查

> 以下字段均来自实际代码审查，非推测。

### 2.1 登录接口

**POST /api/v1/auth/web-login**（[auth.py L16-25](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L16-L25)）

**请求体**（[WebLoginRequest](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/auth.py#L8-L10)）：
```json
{ "username": "admin", "password": "admin123" }
```

**成功响应**（HTTP 200，body.code=200）：
```json
{
  "code": 200,
  "message": "success",
  "data": {
    "access_token": "<JWT>",
    "token_type": "bearer",
    "user_id": 1,
    "username": "admin",
    "nickname": "管理员",
    "roles": ["provider"]
  }
}
```

**失败响应**（HTTP 200，body.code=401）：
```json
{ "code": 401, "message": "用户名或密码错误", "data": null }
```
或 `{ "code": 401, "message": "账号已被禁用" }`

**Token 细节**（[security.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py)）：
- 算法：HS256
- 有效期：1440 分钟（24 小时），由 `ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24` 配置
- 无 refresh token
- 无后端 logout 接口

### 2.2 当前用户接口

**GET /api/v1/auth/me**（[auth.py L40-48](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L40-L48)）

**请求头**：`Authorization: Bearer <access_token>`

**成功响应**：
```json
{
  "code": 200,
  "data": {
    "user_id": 1,
    "username": "admin",
    "nickname": "管理员",
    "phone": "13800000000",
    "roles": ["provider"]
  }
}
```

### 2.3 角色结构

- `roles` 是 `list[str]`，可能包含多个角色（如 `["provider", "brand_admin"]`）。
- 角色编码：`provider`、`brand_admin`、`store_user`（来自 [Role.role_code](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py)）。
- 后端 R7 已加固：`require_store_user` 拒绝 provider/brand_admin 多角色组合；`require_store_applicant` 拒绝 provider/brand_admin。但 Web 后台 `web_guard` 对 POST 仅放行 provider，brand_admin 即使多角色也无法写操作。

### 2.4 接口与前端功能对应表

| 前端功能 | 后端接口 | 状态 |
|---|---|---|
| 登录页提交 | POST /auth/web-login | ✅ 已实现 |
| 登录后拉取用户信息 | GET /auth/me | ✅ 已实现 |
| 退出登录 | 无后端接口（JWT 无状态） | ⚠️ 前端本地清 token |
| Token 刷新 | 无 refresh token | ⚠️ 过期后重新登录 |
| 角色权限判断 | 前端从 roles 数组判断 | ✅ 数据已在 login/me 响应中 |

---

## 第三章：登录系统设计

### 3.1 页面布局

```
┌─────────────────────────────────────┐
│        StoreSync 管理后台            │
│  ┌─────────────────────────────┐   │
│  │  用户名 [____________]       │   │
│  │                             │   │
│  │  密  码 [____________] 👁   │   │
│  │                             │   │
│  │  [      登 录      ]        │   │
│  │                             │   │
│  │  登录接口将在 FE-3-2 接入    │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

### 3.2 组件拆分

- 单文件页面，无需拆子组件（登录页简单）。
- 使用 Element Plus：`el-card`、`el-form`、`el-input`、`el-button`。

### 3.3 请求流程

```
用户输入 username/password
  ↓ 点击登录（或回车）
前端表单校验（必填）
  ↓ 通过
http.post('/auth/web-login', {username, password})
  ↓
后端返回 {code:200, data:{access_token, user_id, username, nickname, roles}}
  ↓ code=200
userStore.setLogin({access_token, username, roles, ...})
  ↓
localStorage 持久化 token/username/roles/user_id/nickname
  ↓
router.push('/dashboard')
  ↓
若 roles 含 store_user（无 provider/brand_admin）→ 提示"无后台权限"并清登录态
```

### 3.4 表单校验

| 字段 | 规则 |
|---|---|
| username | 必填，max_length=64 |
| password | 必填，max_length=128 |

使用 `el-form` 的 `rules` + `ref.validate()`。

### 3.5 成功与失败处理

| 场景 | 处理 |
|---|---|
| 登录成功 | 存 token → 跳 /dashboard |
| body.code=401（密码错/禁用） | ElMessage.error(message)，不跳页 |
| body.code=403（无权限） | ElMessage.error('无后台权限') |
| 网络异常 | ElMessage.error('网络错误，请稍后重试') |
| roles 只含 store_user | ElMessage.error('门店用户请使用小程序')，清登录态，停留在登录页 |

---

## 第四章：后台整体布局设计

### 4.1 页面结构

```
┌─────────┬──────────────────────────────────┐
│  Logo   │  顶栏：面包屑 + 用户下拉           │
│         ├──────────────────────────────────┤
│  菜单   │                                  │
│  (可折叠)│       <router-view />            │
│         │                                  │
└─────────┴──────────────────────────────────┘
```

### 4.2 组件结构

- `layouts/index.vue`：组合以下三个子区域（同文件内 template 分段，不拆子组件）。

### 4.3 菜单区域

- 数据源：`src/config/menus.ts` 导出的菜单配置数组。
- 过滤：根据 `userStore.roles` 过滤可见菜单项。
- 折叠：`el-aside` 的 `width` 动态切换（220px ↔ 64px），用 `collapse` ref 控制。
- 高亮：`el-menu :default-active="route.path"`。

### 4.4 顶部导航

- 面包屑：显示当前路由 `meta.title`。
- 用户下拉：`el-dropdown`，显示 `username` + 角色标签，下拉项含"退出登录"。

### 4.5 内容区域

- `el-main` 包 `<router-view />`，背景 `#f5f7fa`，padding 20px。

---

## 第五章：动态权限设计

### 5.1 角色权限表

| 页面/路由 | provider | brand_admin | store_user | 无角色 |
|---|---|---|---|---|
| /login | ✅ 可访问 | ✅ 可访问 | ✅ 可访问 | ✅ 可访问 |
| /dashboard | ✅ | ✅ | ❌ | ❌ |
| /brands（FE-3-2 后占位） | ✅ | 👁 只读占位 | ❌ | ❌ |
| /stores（FE-3-2 后占位） | ✅ | ✅ | ❌ | ❌ |
| /task-templates（FE-3-3 占位） | ✅ | 👁 只读占位 | ❌ | ❌ |
| /tasks（FE-3-3 占位） | ✅ | 👁 只读 | ❌ | ❌ |
| /submissions（FE-3-4 占位） | ✅ | ❌（按 Q5 只查看任务，不参与审核） | ❌ | ❌ |
| /403 | ✅ | ✅ | ✅ | ✅ |

> 注：本批只建立路由骨架和权限守卫，业务页面留到 FE-3-2 后续批次。

### 5.2 菜单配置（`src/config/menus.ts`）

```ts
// 示意结构，非最终代码
interface MenuItem {
  path: string
  title: string
  icon: string
  roles: string[]   // 可见角色
}

const menus: MenuItem[] = [
  { path: '/dashboard', title: '工作台', icon: 'Odometer', roles: ['provider', 'brand_admin'] },
  // 业务菜单在后续批次补充
]
```

### 5.3 路由 meta 权限字段

```ts
// 路由定义示意
{
  path: '/dashboard',
  meta: { title: '工作台', roles: ['provider', 'brand_admin'] }
}
```

### 5.4 全局路由守卫

```
beforeEach:
  1. 白名单路由（/login、/403）直接放行
  2. 无 token → 跳 /login
  3. 有 token 但访问 /login → 跳 /dashboard
  4. 有 token + 访问业务路由 → 检查 meta.roles 是否与 userStore.roles 有交集
     - 有交集 → 放行
     - 无交集 → 跳 /403
  5. 刷新页面时 roles 为空 → 调 GET /auth/me 拉取用户信息填充 store
```

### 5.5 多角色处理

- 规则：`roles` 数组与 `meta.roles` 有**任意一个交集**即放行。
- 例：用户 roles = `["provider", "brand_admin"]`，访问 `/brands`（roles=['provider']）→ 交集存在 → 放行。
- store_user 单独出现时不允许进任何业务路由。

### 5.6 未授权处理

- 跳 `/403` 页面，显示"无权访问该页面"。
- 不静默跳转，让用户知道被拦截。

---

## 第六章：Token 生命周期设计

### 6.1 保存

- `localStorage.setItem('token', access_token)`
- `localStorage.setItem('user_id', ...)`
- `localStorage.setItem('username', ...)`
- `localStorage.setItem('nickname', ...)`
- `localStorage.setItem('roles', JSON.stringify(...))`
- **不保存密码**。

### 6.2 恢复

- 应用启动时 `userStore` 从 localStorage 初始化 token/roles（已在 FE-3-1 实现）。
- 路由守卫发现 roles 为空但 token 存在时，自动调 `GET /auth/me` 拉取用户信息填充 store。

### 6.3 过期

- JWT 有效期 24 小时。过期后后端返回 body.code=401。
- 前端拦截 401 → 清 localStorage + 跳 /login。
- **无 refresh token**，过期必须重新登录。

### 6.4 退出

- 后端无 logout 接口（JWT 无状态）。
- 前端：清 localStorage + 清 Pinia store + 跳 /login。
- 限制：已签发的 JWT 在过期前仍有效（24 小时内），但前端已清除，无法再使用。这是无状态 JWT 的固有限制，可接受。

### 6.5 多标签页

- 同一浏览器多标签页共享 localStorage。
- 一个标签页退出登录 → localStorage 被清 → 其他标签页下次请求时 401 → 自动跳 /login。
- 不需要额外广播机制（靠 401 被动同步）。

### 6.6 401 防抖

- 当前 [request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts) 在 401 时直接 `window.location.href = '/login'`。
- 多个并发请求同时 401 时会重复赋值。
- 改进：用模块级 `isRedirecting` 标志，确保只跳转一次。

---

## 第七章：文件改动清单

### 7.1 新增文件

| 文件路径 | 用途 |
|---|---|
| `src/api/auth.ts` | 封装 `login()`、`fetchMe()` 接口调用 |
| `src/types/auth.ts` | `LoginResponse`、`UserProfile`、`Role` 类型 |
| `src/utils/permission.ts` | `hasRole(roles, required)`、`hasAnyRole()` 工具 |
| `src/config/menus.ts` | 菜单配置数组 |
| `src/views/error/403.vue` | 无权限页 |
| `src/views/error/404.vue` | 404 页（可选） |

### 7.2 修改文件

| 文件路径 | 修改内容 |
|---|---|
| `src/views/login/index.vue` | 接入真实 `/auth/web-login`，表单校验、Loading、错误提示、roles 检查 |
| `src/stores/user.ts` | 扩展 user_id/nickname/phone 字段；增加 `fetchProfile()` action；增加 `hasRole()` getter |
| `src/router/index.ts` | 路由 meta 加 roles；守卫增加权限校验、刷新时拉取 profile；增加 /403、/:pathMatch(.*)* 路由 |
| `src/api/request.ts` | 401 防抖（`isRedirecting` 标志） |
| `src/layouts/index.vue` | 菜单折叠、用户下拉、面包屑、按 roles 过滤菜单 |

### 7.3 不修改文件

- `backend/**`、`miniprogram/**`、`docs/**`
- `package.json`（不升级依赖）
- `vite.config.ts`（代理已配置好）
- `main.ts`（已注册完整）

---

## 第八章：实施顺序

将 FE-3-2 拆为 6 个可独立验收的小任务：

### 任务 2.1：类型定义与权限工具

- 新增 `src/types/auth.ts`、`src/utils/permission.ts`
- 验收：类型可被 import，工具函数单元逻辑正确

### 任务 2.2：auth API 封装

- 新增 `src/api/auth.ts`，封装 `login()`、`fetchMe()`
- 验收：可调用，TypeScript 类型正确

### 任务 2.3：user store 扩展

- 修改 `src/stores/user.ts`，扩展字段、增加 fetchProfile、hasRole
- 验收：setLogin/logout 正常，fetchProfile 可调

### 任务 2.4：登录页接入真实接口

- 修改 `src/views/login/index.vue`，调 `/auth/web-login`
- 验收：用 admin/admin123 登录成功跳 /dashboard；错误密码提示 401

### 任务 2.5：路由守卫与权限

- 修改 `src/router/index.ts`，加 meta.roles、守卫、/403 路由
- 验收：未登录跳 /login；store_user 角色访问业务路由跳 /403；刷新后 roles 自动恢复

### 任务 2.6：布局完善

- 修改 `src/layouts/index.vue`，菜单折叠、用户下拉、面包屑、动态菜单
- 验收：菜单按角色过滤；退出登录清状态；折叠正常

---

## 第九章：测试与验收标准

| 编号 | 验收项 | 验证方法 |
|---|---|---|
| 2.1 | 类型与工具可用 | `import` 无 TS 报错；`hasRole(['provider'], ['provider'])` 返回 true |
| 2.2 | auth API 可调 | 浏览器 Console 调 `login('admin','admin123')` 返回 Promise |
| 2.3 | store 扩展完整 | 登录后 localStorage 含 user_id/nickname/roles |
| 2.4 | 登录成功 | admin/admin123 → 跳 /dashboard，顶部显示用户名 |
| 2.4 | 登录失败 | 错误密码 → ElMessage 提示"用户名或密码错误"，不跳页 |
| 2.4 | 门店用户拦截 | 用 store_user_test 登录 → 提示"门店用户请使用小程序"，停留登录页 |
| 2.5 | 未登录拦截 | 清空 localStorage → 访问 /dashboard → 跳 /login |
| 2.5 | 403 拦截 | 用 store_user token 访问 /dashboard → 跳 /403 |
| 2.5 | 刷新恢复 | 登录后刷新页面 → 仍在 /dashboard，roles 自动恢复 |
| 2.6 | 菜单过滤 | provider 登录看到全部菜单；brand_admin 看到只读菜单 |
| 2.6 | 退出登录 | 点退出 → 清 localStorage → 跳 /login |
| 2.6 | 401 防抖 | 多个并发请求 401 → 只跳一次 /login |

---

## 第十章：风险与待确认问题

### 10.1 待用户确认

| 编号 | 问题 | 影响 |
|---|---|---|
| Q-2.1 | brand_admin 在 Web 后台的菜单范围：是否只显示"工作台 + 门店管理 + 任务管理（只读）"？提交审核菜单是否对 brand_admin 隐藏？ | 影响菜单配置 |
| Q-2.2 | 门店用户（store_user）误登录 Web 后台时，是提示"请使用小程序"还是允许进入只读的 /dashboard？ | 影响登录后跳转逻辑 |
| Q-2.3 | 无角色用户（刚微信登录未注册）能否访问 Web 后台登录页？还是直接拒绝？ | 影响登录守卫 |
| Q-2.4 | 退出登录是否需要调用后端接口？（后端当前无 logout 接口） | 影响退出逻辑；若无，前端本地清 token 即可 |

### 10.2 技术风险

| 风险 | 缓解 |
|---|---|
| JWT 24 小时过期，用户频繁被踢 | 可接受；后续如需延长，调 `ACCESS_TOKEN_EXPIRE_MINUTES`（后端配置，前端不改） |
| 多标签页退出同步 | 靠 401 被动同步，体验可接受 |
| 前端权限被绕过 | 后端 R1-R7 已强制校验，前端只做体验优化 |

### 10.3 不在本批范围

- 品牌/门店/任务/审核业务页面（FE-3-2 后续批次）
- 文件上传/COS 接入
- 小程序改造
- 后端 API 新增或修改

---

## 附：实际检查的文件清单

### 后端（本轮复核）

- [backend/app/api/v1/auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py) — web-login / wechat-login / me 路由
- [backend/app/schemas/auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/auth.py) — WebLoginRequest / LoginResponse
- [backend/app/services/auth_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py) — web_login 逻辑（含 R10-A 密码迁移）

### 前端（FE-3-1 已交付）

- [admin/src/api/request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts)
- [admin/src/stores/user.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/stores/user.ts)
- [admin/src/router/index.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/router/index.ts)
- [admin/src/layouts/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/layouts/index.vue)
- [admin/src/views/login/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/views/login/index.vue)

---

**本策划文档已生成，未修改任何代码。等待人工审核 Q-2.1 ~ Q-2.4 后，方可进入 FE-3-2 正式开发。**
