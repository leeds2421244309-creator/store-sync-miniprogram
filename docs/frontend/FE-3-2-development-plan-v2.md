# StoreSync FE-3-2：Web 管理后台基础框架与认证系统开发策划（v2）

> 修订日期：2026-12-30
> 本版基于 v1（`docs/frontend/FE-3-2-development-plan.md`）修订，v1 保留不覆盖
> 修订范围：仅策划文档，不含代码实现
> 上游依据：web_guard 实际代码、stores.py 路由、seed.py 种子账号、Q-2.1~Q-2.4 用户确认

---

## 第一章：修订前后差异

| 维度 | v1 原版 | v2 修订版 | 修订原因 |
|---|---|---|---|
| 登录后角色来源 | 直接使用 web-login 返回的 roles | **必须调 GET /auth/me 拉实时角色**，login 返回的 roles 仅作缓存 | R6 已确认 JWT 角色可能过期，前端不能以 login 返回值作为最终授权 |
| 401 处理 | 所有 401 都跳 /login | **区分 4 类 401**：登录失败、/auth/me 失败、Token 过期、业务错误 | 登录密码错误不应触发全局退出 |
| brand_admin 门店修改权限 | 假设 Q1 已实现 | **明确冲突**：后端无门店更新接口，web_guard 拒绝 brand_admin 写操作 | Q1 与后端现实不一致 |
| 多角色处理 | roles 数组有交集即放行 | **明确 6 种组合**的放行/拒绝规则 | 用户已确认组合规则 |
| 测试账号 | 假设 admin/admin123 和 store_user_test 存在 | **只确认 admin/admin123**（seed.py 实有），store_user_test 不存在 | 不臆造账号 |

---

## 第二章：五项技术问题的修订结果

### 2.1 登录后角色真实性

**问题**：v1 设计直接用 web-login 响应中的 roles 做权限判断。

**修订**：
1. web-login 成功后，**只保存 access_token**（不把 login 返回的 roles 作为最终依据）。
2. 立即调用 `GET /auth/me`，用响应中的 roles 作为权限判断依据。
3. localStorage 中的 roles **仅作缓存**，页面刷新时重新拉取 /auth/me 校验。
4. 若 /auth/me 返回 401（token 无效），清除登录态跳 /login。

**理由**：R6 已修复 JWT 角色实时同步，但前端不能假设 login 时的角色在 24 小时内不变。每次应用启动都要通过 /auth/me 重新校验。

**流程**：
```
POST /auth/web-login → 保存 access_token → GET /auth/me → 用 me.roles 判断权限
                                                ↓ 401
                                            清 token 跳 /login
```

### 2.2 Axios 401 处理

**问题**：v1 所有 401 都触发清缓存跳登录，登录密码错误也会触发。

**修订**：区分 4 类 401：

| 场景 | 触发接口 | 处理 |
|---|---|---|
| 登录密码错误 | POST /auth/web-login | ElMessage.error('用户名或密码错误')，**不跳 /login，不清 token**（本来就没有） |
| /auth/me 认证失败 | GET /auth/me | 清 token + 跳 /login（token 已失效） |
| 已认证 API Token 过期 | 其他业务接口 | 清 token + 跳 /login（带 `isRedirecting` 防抖） |
| 业务错误（如 403） | 任意接口 | ElMessage.error(message)，不跳页 |

**实现要点**：
- 用 `config.url` 判断是否为 `/auth/web-login`，是则不触发全局退出。
- 用模块级 `isRedirecting` 标志防止并发 401 重复跳转。

### 2.3 brand_admin 门店修改权限

**问题**：Q1 说"brand_admin 可修改自己品牌下门店资料"，但后端现实如何？

**审查证据**：

1. **stores.py 路由**（[stores.py L27-83](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L27-L83)）只有 4 个接口：
   - `POST /store-registrations`（提交注册申请）
   - `GET /store-registrations`（列表）
   - `GET /store-registrations/{id}`（详情）
   - `POST /store-registrations/{id}/review`（审核通过/驳回）
   - **没有门店资料更新接口**（无 PUT /stores/{id}）

2. **web_guard 实现**（[permissions.py L36-43](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L36-L43)）：
   ```python
   if request.method not in _READ_METHODS and PROVIDER not in user_roles:
       raise ForbiddenError("品牌管理员为只读角色，无操作权限")
   ```
   - brand_admin 的所有写操作（POST/PUT/PATCH/DELETE）被显式拒绝。

**结论**：Q1 "brand_admin 可修改门店资料" **与后端现状冲突**：
- 后端根本没有门店资料更新接口
- 即使将来补接口，web_guard 也会拒绝 brand_admin 的写操作

**最小权限调整方案**（不在本批实施，留待 FE-3-3）：
- 方案 A：Q1 改为"brand_admin 门店资料只读"，与 web_guard 现状一致。
- 方案 B：若必须支持 brand_admin 修改门店，需后端：
  1. 新增 `PUT /stores/{id}` 接口
  2. 修改 web_guard 对门店更新接口放行 brand_admin（或用独立守卫）
  3. brand_scope 强制校验该门店属于 brand_admin 的品牌
- **本批不实施任何后端修改**。

**本批处理**：前端菜单按 Q-2.1 设计，brand_admin 门店管理页面为只读，不显示编辑按钮。

### 2.4 多角色权限

**问题**：v1 只说"有交集即放行"，未明确 6 种组合。

**修订**（以 /auth/me 返回的 roles 为准）：

| 用户角色组合 | Web 后台访问 | 处理 |
|---|---|---|
| provider | ✅ 允许 | 按 provider 权限 |
| brand_admin | ✅ 允许 | 按 brand_admin 只读权限 |
| store_user | ❌ 拒绝 | 提示"请使用微信小程序"，清登录态 |
| provider + brand_admin | ✅ 允许 | 按 provider 权限处理（取最高权限） |
| brand_admin + store_user | ❌ 拒绝 | 提示"请使用微信小程序"，清登录态 |
| 无角色 | ❌ 拒绝 | 提示"无权限访问"，清登录态 |

**判断逻辑**：
```
if 'provider' in roles: 放行（最高权限）
elif 'brand_admin' in roles and 'store_user' not in roles: 放行（只读）
else: 拒绝
```

### 2.5 测试账号

**问题**：v1 假设 admin/admin123 和 store_user_test 存在。

**审查**：[seed.py L17-22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/scripts/seed.py#L17-L22) 只创建 1 个账号：
- `admin` / `admin123`（provider 角色）

**结论**：
- ✅ 确认 `admin/admin123` 存在（seed 脚本创建）
- ❌ `store_user_test` **不存在**，不臆造
- 本批测试用 admin/admin123 验证 provider 登录
- brand_admin 测试账号需在 FE-3-3 通过 SQL 创建（不在本批）
- store_user 测试通过小程序端，不在 Web 后台测试范围

---

## 第三章：四项产品规则的确认结果

### Q-2.1：brand_admin 菜单

**确认**：
- 显示：工作台、门店管理、任务管理（只读）
- 不显示：品牌编辑、任务模板创建、任务发布、提交审核

**前端实现**：`src/config/menus.ts` 按 roles 过滤，brand_admin 只看到上述 3 项。

### Q-2.2：store_user 登录 Web 后台

**确认**：拒绝进入。登录后检查 /auth/me 返回的 roles，若只含 store_user 或 brand_admin+store_user 组合 → 提示"请使用微信小程序"，清登录态，停留登录页。

### Q-2.3：无角色用户

**确认**：登录页可以访问（无角色用户能看到登录页），但登录后 /auth/me 返回空 roles → 拒绝进入 dashboard，提示"无权限访问"，清登录态。

### Q-2.4：退出登录

**确认**：后端无 logout 接口。前端清 localStorage + Pinia store → 跳 /login。不新增后端接口。

---

## 第四章：brand_admin 门店修改权限审查证据

### 4.1 后端代码证据

| 证据 | 位置 | 结论 |
|---|---|---|
| stores.py 路由列表 | [stores.py L27-83](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L27-L83) | 只有 4 个接口，无门店更新 |
| web_guard 写操作拒绝 | [permissions.py L41-42](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L41-L42) | brand_admin 写操作被拒 |
| brand_scope 校验 | [brand_scope.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_scope.py) | 读操作已强制品牌隔离 |

### 4.2 冲突结论

**Q1（brand_admin 可修改门店）与后端现状冲突**。本批前端不实现门店编辑按钮，待 FE-3-3 用户决策：
- 选项 A：Q1 改为只读（与后端一致）
- 选项 B：后端补门店更新接口 + 调整 web_guard（需后端开发）

---

## 第五章：最终文件清单

### 5.1 新增文件

| 文件路径 | 用途 |
|---|---|
| `src/api/auth.ts` | 封装 login()、fetchMe() |
| `src/types/auth.ts` | LoginResponse、UserProfile 类型 |
| `src/utils/permission.ts` | hasProvider()、hasBrandAdmin()、isWebAllowed(roles) 等 |
| `src/config/menus.ts` | 菜单配置（按 roles 过滤） |
| `src/views/error/403.vue` | 无权限页 |

### 5.2 修改文件

| 文件路径 | 修改内容 |
|---|---|
| `src/views/login/index.vue` | 接入真实 /auth/web-login → 调 /auth/me → 按 roles 判断放行/拒绝 |
| `src/stores/user.ts` | 扩展字段；增加 fetchProfile()；roles 仅作缓存 |
| `src/router/index.ts` | meta.roles；守卫按 2.4 多角色规则；刷新时调 /auth/me |
| `src/api/request.ts` | 401 分类处理；isRedirecting 防抖；/auth/web-login 失败不触发全局退出 |
| `src/layouts/index.vue` | 菜单按 roles 过滤；用户下拉；面包屑；折叠 |

### 5.3 不修改文件

- `backend/**`、`miniprogram/**`、`docs/**`
- `package.json`、`vite.config.ts`、`main.ts`

---

## 第六章：FE-3-2 实施顺序

| 任务 | 内容 | 验收 |
|---|---|---|
| 2.1 | 类型定义 + 权限工具 | `isWebAllowed(['provider'])` = true；`isWebAllowed(['store_user'])` = false |
| 2.2 | auth API 封装 | login()、fetchMe() 可调，TS 类型正确 |
| 2.3 | user store 扩展 | fetchProfile() 调 /auth/me，roles 来自 me |
| 2.4 | 登录页接入 | admin/admin123 登录成功跳 /dashboard；密码错提示不跳页 |
| 2.5 | 路由守卫 | 多角色规则生效；store_user 拒绝；刷新后 /auth/me 恢复 |
| 2.6 | 布局完善 | 菜单按 roles 过滤；退出清状态；401 防抖 |

---

## 第七章：测试验收标准

| 编号 | 验收项 | 验证方法 |
|---|---|---|
| 2.1 | 权限工具正确 | `isWebAllowed(['provider','brand_admin'])` = true；`isWebAllowed(['brand_admin','store_user'])` = false |
| 2.2 | auth API 可调 | Console 调 login('admin','admin123') 返回 Promise |
| 2.3 | roles 来自 /auth/me | 登录后 Network 面板确认调用了 /auth/me |
| 2.4 | 登录成功 | admin/admin123 → 跳 /dashboard，顶部显示"管理员" |
| 2.4 | 密码错误 | 错误密码 → ElMessage 提示，**不跳 /login** |
| 2.4 | store_user 拒绝 | （用 SQL 临时建 store_user 账号测试）→ 提示"请使用小程序" |
| 2.5 | 未登录拦截 | 清 localStorage → 访问 /dashboard → 跳 /login |
| 2.5 | 403 拦截 | 用无 token 访问 → 跳 /403 |
| 2.5 | 刷新恢复 | 登录后刷新 → 调 /auth/me → 仍在 /dashboard |
| 2.6 | 菜单过滤 | admin（provider）看到全部菜单 |
| 2.6 | 退出登录 | 点退出 → 清 localStorage → 跳 /login |
| 2.6 | 401 防抖 | 多个并发 401 → 只跳一次 /login |

---

## 第八章：未解决风险

| 风险 | 状态 | 处理时机 |
|---|---|---|
| Q1 brand_admin 门店修改权限冲突 | 未解决 | FE-3-3 用户决策 |
| 无 brand_admin 测试账号 | 未解决 | FE-3-3 通过 SQL 创建 |
| 无 store_user Web 测试账号 | 未解决（store_user 走小程序） | 不在本批范围 |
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

**本 v2 策划文档已生成，未修改任何代码。等待人工审核后，方可进入 FE-3-2 正式开发。**
