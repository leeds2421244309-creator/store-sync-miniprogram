# StoreSync 前端开发第一阶段：项目审查与策划报告

> 审查日期：2026-12-30
> 审查范围：`miniprogram/`、`admin/`、`backend/`、`docs/`
> 审查方式：只读静态审查，未修改任何代码、未安装依赖、未执行数据库变更
> 上游依据：R9 全局安全审计、R10-A/B 已完成修复、`docs/LOG/1230前端建设启动前进度与待办.md`

---

## 1. 项目现状审查

### 1.1 微信小程序（miniprogram/）

**目录结构实际状态**（基于 Glob 全量扫描，非推测）：

```
miniprogram/
├── project.config.json          # CloudBase quickstart 模板配置
├── cloudfunctions/
│   └── quickstartFunctions/     # 云函数：getOpenId/创建集合/CRUD sales 集合
└── miniprogram/
    ├── app.js                   # 已改造：baseUrl=127.0.0.1:8000，token 缓存
    ├── app.json                 # 注册了 4 个页面，但只有 2 个真实存在
    ├── app.wxss
    ├── sitemap.json
    ├── utils/
    │   └── request.js           # 已改造：wx.request 拦截器，自动带 token，401 跳登录
    └── pages/
        ├── login/               # 已改造：wx.login → /auth/wechat-login
        └── index/               # CloudBase 模板残留（云托管/云函数/数据库展示页）
```

**关键事实**：

| 项 | 状态 | 证据 |
|---|---|---|
| app.json 注册的 `pages/tasks/index` | **不存在** | [app.json L5](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/app.json#L5) 注册了但文件系统无此目录 |
| app.json 注册的 `pages/profile/index` | **不存在** | [app.json L6](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/app.json#L6) 注册了但文件系统无此目录 |
| `pages/index/index.js` | **CloudBase 模板残留** | [index.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/pages/index/index.js) 调用 `wx.cloud.callFunction`，展示"云托管/云函数/数据库/云存储"能力列表 |
| tabBar 配置 | **配置了不存在的页面** | [app.json L25-31](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/app.json#L25-L31) 配置了 tasks/profile 两个 tab，但页面文件不存在 |
| cloudfunctions/ | **遗留依赖** | [quickstartFunctions/index.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/cloudfunctions/quickstartFunctions/index.js) 是 CloudBase sales 集合 CRUD，与 FastAPI 后端无关 |
| project.config.json | **CloudBase 模板** | L3 `"cloudfunctionRoot": "cloudfunctions/"`，L48 `"projectname": "quickstart-wx-cloud"`，appid 为 wx0337e17bc67f69a5 |

**已完成改造的部分**（可复用）：

| 文件 | 已实现能力 | 复用价值 |
|---|---|---|
| [app.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/app.js) | baseUrl 指向 127.0.0.1:8000、token/userInfo 全局缓存、onLaunch 恢复登录态 | **高**，保留 globalData 结构 |
| [utils/request.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/utils/request.js) | wx.request Promise 封装、自动带 `Authorization: Bearer`、401 清缓存跳登录、非 200 弹 toast | **高**，直接复用，需补 `/api/v1` 前缀 |
| [pages/login/index.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/pages/login/index.js) | wx.login 拿 code → POST /auth/wechat-login → 存 token → switchTab 首页 | **高**，直接复用，需补"非门店用户引导注册"分支 |

**需要清理的 CloudBase 残留**：
- `cloudfunctions/` 整个目录（与 FastAPI 后端无关）
- `pages/index/index.js` 的云能力展示逻辑（重写为业务首页）
- `project.config.json` 的 `cloudfunctionRoot` 字段（改为空或删除）
- `app.js` 中无 `wx.cloud.init`（已是纯 HTTP 模式，正确）

### 1.2 Vue 管理后台（admin/）

**完全不存在。** 项目根目录无 `admin/` 文件夹，无 `package.json`、无 `vite.config.ts`、无任何 Vue 工程文件。

需要从零初始化：Vite + Vue 3 + TypeScript + Element Plus + Pinia + Vue Router + Axios。

### 1.3 后端 API 现状（R9 审计已确认）

**已挂载的 7 个路由模块**（[api/v1/__init__.py L9-15](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L9-L15)）：

| 模块 | 前缀 | 路由文件 | 状态 |
|---|---|---|---|
| 认证 | /api/v1/auth | [auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py) | ✅ 已实现 |
| 品牌 | /api/v1/brands | [brands.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/brands.py) | ✅ 已实现 |
| 门店注册 | /api/v1/store-registrations | [stores.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py) | ✅ 已实现 |
| 任务模板 | /api/v1/task-templates | [task_templates.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/task_templates.py) | ✅ 已实现 |
| 任务发布 | /api/v1/tasks | [tasks.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/tasks.py) | ✅ 已实现 |
| 门店任务 | /api/v1/my-tasks | [submissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py) | ✅ 已实现 |
| 提交审核 | /api/v1/submissions | [submissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py) | ✅ 已实现 |
| 工作台 | /api/v1/dashboard | [dashboard.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/dashboard.py) | ✅ 已实现 |

**未挂载**（[api/v1/__init__.py L18](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L18) 注释状态）：
- `/api/v1/files` 文件上传下载路由（R8 已确认 COS 未接入，占位实现）

---

## 2. 后端 API 对照表（前端联调依据）

> 所有接口前缀 `/api/v1/`，统一响应 `{code, message, data}`，HTTP 状态码恒 200。

### 2.1 认证模块

| 方法 | 路径 | 权限 | 请求体 | 响应 data | 前端用途 |
|---|---|---|---|---|---|
| POST | /auth/wechat-login | 公开 | `{code}` | `{access_token, user}` | 小程序登录 |
| POST | /auth/web-login | 公开 | `{username, password}` | `{access_token, user_id, username, nickname, roles}` | Web 后台登录 |
| GET | /auth/me | 已登录 | - | `{user_id, username, nickname, phone, roles}` | 当前用户信息 |

### 2.2 品牌模块（Web 后台）

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| GET | /brands | web_guard（GET 放行 provider+brand_admin） | query: page, page_size, keyword | `{items, total, page, page_size}` |
| POST | /brands | web_guard（POST 仅 provider） | `{brand_name, description, contact_name, contact_phone}` | BrandResponse |
| GET | /brands/{id} | web_guard + brand_scope 404 | - | BrandResponse |
| PUT | /brands/{id} | web_guard（仅 provider） | 同创建 | BrandResponse |
| DELETE | /brands/{id} | web_guard（仅 provider） | - | null（软删除） |

### 2.3 门店注册模块

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| POST | /store-registrations | require_store_applicant（拒绝 provider/brand_admin） | `{brand_id, store_name, contact_name, contact_phone, address, business_license}` | RegistrationResponse（status=0） |
| GET | /store-registrations | web_guard + brand_scope 过滤 | query: page, page_size, status | 分页列表 |
| GET | /store-registrations/{id} | web_guard + brand_scope 404 | - | RegistrationResponse |
| POST | /store-registrations/{id}/review | web_guard（POST 仅 provider） | `{result: 1\|2, review_comment}` | RegistrationResponse（status=1 通过 / 2 驳回） |

### 2.4 任务模板模块（Web 后台）

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| GET | /task-templates | web_guard + brand_scope | query: page, page_size, keyword | 分页列表 |
| POST | /task-templates | require_provider | `{brand_id, name, description}` | TemplateResponse |
| GET | /task-templates/{id} | web_guard + brand_scope 404 | - | TemplateResponse |
| PUT | /task-templates/{id} | require_provider | 同创建 | TemplateResponse |
| GET | /task-templates/{id}/versions | web_guard + brand_scope | - | `{items: VersionResponse[]}` |
| POST | /task-templates/{id}/versions | require_provider | `{version_number, schema_json, is_published}` | VersionResponse |

### 2.5 任务发布模块（Web 后台）

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| GET | /tasks | web_guard + brand_scope | query: page, page_size, status | 分页列表 |
| POST | /tasks/publish | require_provider | `{brand_id, template_id, version_id, title, description, publish_type: 1\|2, store_ids?}` | TaskResponse（含 assignments 列表） |
| GET | /tasks/{id} | web_guard + brand_scope 404 | - | TaskResponse |
| GET | /tasks/{id}/assignments | web_guard + brand_scope | - | `{items: AssignmentResponse[]}` |

### 2.6 门店任务模块（小程序端）

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| GET | /my-tasks | require_store_user | query: status | `{items: AssignmentResponse[]}` |
| GET | /my-tasks/{id}/draft | require_store_user + _get_my_assignment | - | `{assignment, draft}` 或 null |
| PUT | /my-tasks/{id}/draft | require_store_user + _get_my_assignment | `{content_json}` | DraftResponse |
| POST | /my-tasks/{id}/submit | require_store_user + _get_my_assignment | `{content_json}` | SubmissionResponse（status=1 待审核） |
| GET | /my-tasks/{id}/submissions | require_store_user + _get_my_assignment | - | `{items: SubmissionResponse[]}` |

### 2.7 提交审核模块（Web 后台）

| 方法 | 路径 | 守卫 | 请求 | 响应 |
|---|---|---|---|---|
| POST | /submissions/{id}/review | web_guard（POST 仅 provider） | `{result: 1\|2, review_comment}` | SubmissionResponse |

### 2.8 工作台模块（Web 后台）

| 方法 | 路径 | 守卫 | 响应 |
|---|---|---|---|
| GET | /dashboard/overview | web_guard + brand_scope | `{pending_registrations, pending_submissions, completed_submissions, active_tasks, ...}` |

---

## 3. 关键技术方案

### 3.1 动态表单渲染（最大难点）

**后端 schema_json 结构**（[schemas/task_template.py VersionResponse](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task_template.py)）：

```json
{
  "fields": [
    {
      "field_key": "store_name",
      "field_label": "门店名称",
      "field_type": "text | textarea | radio | checkbox | date | phone | image | video",
      "required": true,
      "placeholder": "请输入...",
      "sort_order": 1,
      "options": [{"label": "选项A", "value": "a"}],
      "validation": {"max_length": 128}
    }
  ]
}
```

**渲染方案**：

| field_type | 小程序组件 | Web 后台组件（Element Plus） | 备注 |
|---|---|---|---|
| text | `<input>` | `<el-input>` | 单行文本 |
| textarea | `<textarea>` | `<el-input type="textarea">` | 多行 |
| radio | `<radio-group>` | `<el-radio-group>` | 用 options 渲染 |
| checkbox | `<checkbox-group>` | `<el-checkbox-group>` | 多选，值为数组 |
| date | `<picker mode="date">` | `<el-date-picker>` | YYYY-MM-DD |
| phone | `<input type="number">` | `<el-input>` + 校验 | 11 位手机号 |
| image | `<button bindtap="chooseImage">` + 上传 | `<el-upload>` | 需 COS STS（见 §3.4） |
| video | `<button bindtap="chooseVideo">` + 上传 | `<el-upload>` | 需 COS STS |

**前端实现要点**：
1. 拿到 `VersionResponse.schema_json` 后，按 `sort_order` 排序字段。
2. 遍历 `fields`，根据 `field_type` switch 渲染对应组件。
3. 表单值用一个对象存储：`formData[field_key] = value`。
4. 提交时 `content_json = formData`，key 与 `field_key` 一一对应。
5. 草稿恢复：从 `GET /my-tasks/{id}/draft` 拿到 `content_json`，回填到 formData。

### 3.2 任务版本识别

- `TaskResponse` 包含 `template_id` + `version_id` + `version_number`。
- 门店端 `GET /my-tasks/{id}` 返回的 AssignmentResponse 已关联到具体 version_id。
- 小程序渲染表单时，从 AssignmentResponse → TaskResponse → template_id/version_id → 拉取 `GET /task-templates/{id}/versions` 找对应 version 的 schema_json。
- **简化**：建议后端在 AssignmentResponse 中直接返回 `schema_json`（避免前端多次请求）。本轮不修改后端，前端通过 `GET /tasks/{id}` 拿 version_id，再 `GET /task-templates/{template_id}/versions` 匹配。

### 3.3 草稿保存与恢复

**后端机制**（[submission_service.py L86-101](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L86-L101)）：
- `submission_drafts` 表有 `uk_assignment_id` 唯一索引（一个门店任务只有一份草稿）。
- `PUT /my-tasks/{id}/draft` 是 upsert：存在则更新，不存在则插入。
- `GET /my-tasks/{id}/draft` 返回当前草稿或 null。

**前端实现**：
1. 用户填写表单时，每次切换字段或点击"保存草稿"按钮 → 调 `PUT /my-tasks/{id}/draft {content_json: formData}`。
2. 进入页面时先 `GET /my-tasks/{id}/draft`，若有数据回填 formData。
3. 草稿保存不更新 `assignment.status`（仍是 1 待完成或 4 待修改）。
4. 正式提交 `POST /my-tasks/{id}/submit` 才会把 `assignment.status` 改为 3 待审核、`submission.status=1`。

### 3.4 文件上传（COS + STS）

**现状**：R8 已确认 COS 未接入，`/files` 路由被注释。前端现阶段无法真正上传文件。

**衔接方案**：
1. **现阶段**：image/video 字段先做占位——前端渲染一个"上传"按钮，但点击后用 `wx.chooseImage` 选本地图，base64 存到 content_json（仅开发期）。
2. **COS 接入后**（后端新增 `/files/sts` 接口）：
   - 小程序先调后端拿 STS 临时凭证。
   - 直接用 `wx.uploadFile` 或 COS SDK 上传到 COS。
   - 上传成功后拿到 object_key，存入 content_json 对应字段。
3. **前端抽象**：把上传逻辑封装成 `utils/upload.js`，输入本地文件路径，返回可访问 URL/object_key。COS 接入前返回 mock，接入后切换实现。

### 3.5 登录状态与角色权限

**角色清单**（[schemas/auth.py LoginResponse](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/auth.py)）：
- `provider`：服务商，全平台管理。
- `brand_admin`：品牌管理员，只读品牌级数据。
- `store_user`：门店用户，操作本人门店任务。
- 无角色：微信登录新用户，只能提交门店注册申请。

**前端权限实现**：

| 端 | 实现 |
|---|---|
| 小程序 | 登录后检查 `roles`：无角色 → 强制跳注册申请页；store_user → 进入任务中心；其他角色 → 提示"无门店权限" |
| Web 后台 | 登录后检查 `roles`：仅 provider 可登录后台（brand_admin 只读但当前 web_guard POST 已拒绝）；路由守卫根据 roles 控制菜单显示 |

**关键原则**（R9 已确认）：**前端权限控制只是用户体验优化，不能代替后端校验**。后端 R1-R7 已在 Router 层强制鉴权，前端只需隐藏不该显示的按钮/菜单。

### 3.6 统一响应格式与错误处理

**后端约定**（R9 已确认）：
- HTTP 状态码恒 200。
- 真实业务码在 `body.code`：200 成功、400 业务错误、401 未登录/过期、403 权限不足、404 资源不存在、500 服务器错误。

**前端拦截器**（小程序 [request.js](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/utils/request.js) 已实现）：
- `body.code === 200` → resolve(body.data)。
- `body.code === 401` → 清 token，跳登录页。
- 其他 code → `wx.showToast({title: body.message})`。

**Web 后台需新建 axios 拦截器**：同样按 `body.code` 判断，401 跳 /login，其他 code 用 ElMessage 提示。

### 3.7 品牌/门店数据隔离

**后端已强制**（R1-R3 修复）：
- 所有品牌级查询通过 `brand_scope.get_admin_brand_id` 在 SQL where 层过滤。
- brand_admin 无法通过修改请求体 brand_id 绕过。
- 门店端通过 `_get_my_assignment` 校验 store_id 归属。

**前端只需**：
- 不主动传 brand_id（后端会从 user_relations 解析）。
- 列表数据由后端按品牌过滤返回，前端不做额外过滤。

---

## 4. 小程序页面规划

| 模块 | 页面 | 路径 | 依赖接口 | 优先级 |
|---|---|---|---|---|
| 登录注册 | 微信登录 | /pages/login/index | POST /auth/wechat-login | P0 |
| 登录注册 | 门店注册申请 | /pages/register/index | POST /store-registrations, GET /brands (公开列表) | P0 |
| 登录注册 | 注册审核状态 | /pages/register-status/index | GET /store-registrations/me（需后端补此接口） | P1 |
| 首页 | 门店信息 + 待办摘要 | /pages/index/index | GET /my-tasks (统计), GET /auth/me | P0 |
| 任务中心 | 任务列表（按状态筛选） | /pages/tasks/index | GET /my-tasks?status= | P0 |
| 任务中心 | 任务详情 + 动态表单 | /pages/task-detail/index | GET /my-tasks/{id}/draft, PUT /my-tasks/{id}/draft, POST /my-tasks/{id}/submit | P0 |
| 提交记录 | 我的提交历史 | /pages/submissions/index | GET /my-tasks/{id}/submissions | P1 |
| 个人中心 | 个人信息 + 门店信息 | /pages/profile/index | GET /auth/me | P1 |

**注意**：当前 `app.json` 注册的 `pages/tasks/index`、`pages/profile/index` 是占位，开发时需要新建实际文件。

---

## 5. Web 后台页面规划

| 模块 | 页面 | 路由 | 依赖接口 | 优先级 |
|---|---|---|---|---|
| 登录 | 账号密码登录 | /login | POST /auth/web-login | P0 |
| 工作台 | 数据概览 | /dashboard | GET /dashboard/overview | P0 |
| 品牌管理 | 品牌列表 | /brands | GET /brands | P0 |
| 品牌管理 | 品牌新建/编辑 | /brands/new, /brands/:id/edit | POST/PUT /brands | P0 |
| 门店管理 | 门店注册审核列表 | /stores/registrations | GET /store-registrations | P0 |
| 门店管理 | 审核详情 | /stores/registrations/:id | GET /store-registrations/{id}, POST /review | P0 |
| 任务模板 | 模板列表 | /task-templates | GET /task-templates | P1 |
| 任务模板 | 模板新建 + 动态表单设计器 | /task-templates/new | POST /task-templates, POST /versions | P1 |
| 任务发布 | 任务发布页 | /tasks/publish | POST /tasks/publish, GET /brands, GET /task-templates | P1 |
| 任务发布 | 发布记录列表 | /tasks | GET /tasks | P1 |
| 提交审核 | 提交列表 | /submissions | GET /my-tasks?status=3（或后端补 GET /submissions） | P1 |
| 提交审核 | 审核详情 | /submissions/:id | POST /submissions/{id}/review | P1 |
| 系统 | 账号信息 | /profile | GET /auth/me | P2 |

**注意**：当前后端**没有** `GET /submissions` 列表接口（提交审核列表）。门店端的提交通过 `/my-tasks/{id}/submissions` 拿，Web 后台要按品牌/待审核状态列出所有提交，需要后端补接口（本轮不修改后端，标注为待办）。

---

## 6. 分批开发计划

### 6.1 顺序决策：先做 Web 后台还是小程序？

**推荐先做 Web 管理后台（FE-3），再做小程序（FE-1/FE-2）。**

理由：
1. Web 后台可以用真实数据驱动——创建品牌、门店、任务模板、发布任务，为小程序端提供测试数据。
2. Web 后台用 Axios + Element Plus，开发效率高，不依赖微信开发者工具。
3. 小程序端的动态表单、COS 上传复杂度高，需要 Web 后台先把任务模板和数据准备好。
4. R10-B 已强制生产配置校验，Web 后台开发时用 dev 环境即可，不冲突。

### 6.2 批次清单

#### 批次 FE-3-1：Web 后台工程初始化（第一个正式开发批次）

| 项 | 内容 |
|---|---|
| 开发目标 | 跑通 Vite + Vue3 + TS + Element Plus + Pinia + Router + Axios 骨架 |
| 功能范围 | 初始化 admin/ 工程、配置 Vite proxy、Axios 拦截器、登录页、路由守卫、基础布局 |
| 预计修改文件 | admin/package.json、admin/vite.config.ts、admin/src/main.ts、admin/src/router/index.ts、admin/src/store/user.ts、admin/src/api/request.ts、admin/src/views/login.vue、admin/src/layout/index.vue |
| 前置依赖 | 无 |
| 后端 API 依赖 | POST /auth/web-login, GET /auth/me |
| 验收标准 | ① admin 工程 `npm run dev` 启动；② 用 admin/admin123 登录成功；③ token 存 localStorage；④ 401 跳登录；⑤ 布局含侧边菜单 + 顶栏 + 内容区 |
| 风险 | ① Vite proxy 配置错误导致联调不通；② Element Plus 按需引入配置复杂 |

#### 批次 FE-3-2：Web 品牌与门店管理

| 项 | 内容 |
|---|---|
| 开发目标 | 完成品牌 CRUD + 门店注册审核流程 |
| 功能范围 | 品牌列表/新建/编辑/删除、门店注册列表/审核通过/驳回 |
| 预计修改文件 | admin/src/views/brands/*.vue、admin/src/views/stores/*.vue、admin/src/api/brands.ts、admin/src/api/stores.ts |
| 前置依赖 | FE-3-1 |
| 后端 API 依赖 | 全部品牌 + 门店注册接口 |
| 验收标准 | ① provider 可创建品牌；② brand_admin 登录后只看到自己品牌；③ 注册申请可审核通过/驳回；④ 驳回时必填审核意见 |
| 风险 | brand_admin 只读权限前端要隐藏操作按钮（但后端已强制） |

#### 批次 FE-3-3：Web 任务模板与发布

| 项 | 内容 |
|---|---|
| 开发目标 | 完成任务模板设计器 + 任务发布 |
| 功能范围 | 模板列表/新建、动态字段配置（8 种 field_type）、版本管理、按品牌/指定门店发布任务 |
| 预计修改文件 | admin/src/views/task-templates/*.vue、admin/src/views/tasks/*.vue、admin/src/api/templates.ts、admin/src/api/tasks.ts、admin/src/components/DynamicFormDesigner.vue |
| 前置依赖 | FE-3-2（需先有品牌和门店数据） |
| 后端 API 依赖 | 全部任务模板 + 任务发布接口 |
| 验收标准 | ① 可创建模板并配置字段；② 可发布到全品牌门店或指定门店；③ 跨品牌门店被拒绝（后端 R3 已覆盖） |
| 风险 | 动态表单设计器复杂度高，8 种 field_type 都要可视化配置 |

#### 批次 FE-3-4：Web 提交审核

| 项 | 内容 |
|---|---|
| 开发目标 | 完成提交列表 + 审核通过/驳回 |
| 功能范围 | 待审核提交列表、提交详情（含 content_json 渲染、图片视频占位查看）、审核操作 |
| 预计修改文件 | admin/src/views/submissions/*.vue、admin/src/api/submissions.ts |
| 前置依赖 | FE-3-3（需先有门店提交） |
| 后端 API 依赖 | POST /submissions/{id}/review（列表接口需后端补 GET /submissions） |
| 验收标准 | ① 可看到待审核提交；② 通过/驳回操作正确更新状态；③ 驳回必填意见 |
| 风险 | **后端缺提交列表接口**，需先补 GET /submissions（标注为后端待办） |

#### 批次 FE-1：小程序基础设施

| 项 | 内容 |
|---|---|
| 开发目标 | 清理 CloudBase 模板，建立小程序业务工程骨架 |
| 功能范围 | 删除 cloudfunctions/、重写 pages/index、补全 app.json 页面注册、改造 request.js 加 /api/v1 前缀、全局样式 |
| 预计修改文件 | miniprogram/miniprogram/app.json、app.wxss、utils/request.js、pages/index/*（重写） |
| 前置依赖 | 无（可与 FE-3 并行） |
| 后端 API 依赖 | 无 |
| 验收标准 | ① 小程序编译无报错；② tabBar 三个页面可正常切换；③ request.js 自动带 /api/v1 前缀 |
| 风险 | 删 CloudBase 模板时勿删 login/index.js 的 wx.login 逻辑 |

#### 批次 FE-2：小程序核心闭环

| 项 | 内容 |
|---|---|
| 开发目标 | 完成微信登录 → 注册申请 → 任务中心 → 动态表单填写 → 提交 → 审核状态查看 闭环 |
| 功能范围 | 登录页改造（含非门店用户分支）、注册申请页、首页摘要、任务列表、任务详情 + 动态表单 + 草稿、提交记录、个人中心 |
| 预计修改文件 | miniprogram/miniprogram/pages/login/index.js（改造）、pages/register/*、pages/index/*（重写）、pages/tasks/*、pages/task-detail/*、pages/submissions/*、pages/profile/*、components/DynamicForm/* |
| 前置依赖 | FE-1 + FE-3-3（需 Web 后台先发布任务模板和任务） |
| 后端 API 依赖 | 全部门店端接口 |
| 验收标准 | ① 微信 code 登录成功；② 无角色用户可提交注册；③ store_user 可看到分配的任务；④ 可填写动态表单、保存草稿、提交；⑤ 可看到审核状态 |
| 风险 | ① 动态表单 8 种 field_type 渲染；② 小程序不能访问 localhost，需配代理；③ COS 上传占位 |

#### 批次 FE-4：联调与验收

| 项 | 内容 |
|---|---|
| 开发目标 | 前后端完整联调，修复所有联调问题 |
| 功能范围 | 双端联调、状态枚举对齐、错误处理边界、token 过期处理、真实 COS 上传接入 |
| 前置依赖 | FE-2 + FE-3-4 |
| 验收标准 | ① 全业务流程跑通；② R1-R8 业务规则在前端正确体现；③ 无 console 报错 |

---

## 7. 风险与待确认事项

### 7.1 必须解决的阻塞项

| 编号 | 问题 | 影响 | 建议处理时机 |
|---|---|---|---|
| B1 | 后端缺 `GET /submissions` 列表接口（Web 审核页） | FE-3-4 无法实现 | FE-3-4 开始前补后端接口 |
| B2 | 后端缺 `GET /store-registrations/me` 接口（小程序查自己的注册状态） | 小程序注册状态页无法实现 | FE-2 开始前补后端接口 |
| B3 | COS 未接入，image/video 字段无法真实上传 | 动态表单只能用占位 | 上线前接入 |
| B4 | 小程序合法域名未配置 | 真机预览不通 | 上线前配置 |

### 7.2 待用户确认的业务规则

| 编号 | 问题 | 影响 |
|---|---|---|
| Q1 | brand_admin 在 Web 后台是否完全只读？当前 web_guard 对 POST 已拒绝，但 UI 是否要隐藏所有"新建/编辑/删除"按钮？ | 影响 FE-3-2/3-3 按钮显示逻辑 |
| Q2 | 门店注册申请提交后，用户能否撤回或修改？当前后端无撤回接口 | 影响小程序注册页设计 |
| Q3 | 任务提交后（status=3 待审核），门店用户能否主动撤回？当前后端无撤回接口 | 影响小程序提交页设计 |
| Q4 | 图片/视频字段的大小、数量限制？当前后端无校验（COS 未接入） | 影响动态表单设计器配置 |
| Q5 | Web 后台是否需要操作日志查看？当前后端 Log 表存在但无查询接口 | 影响系统管理模块范围 |

### 7.3 技术风险

1. **动态表单是最大难点**：8 种 field_type，小程序和 Web 都要实现一遍，建议先做 Web 设计器，小程序只做渲染。
2. **小程序不能访问 localhost**：开发期需勾选"不校验合法域名"，真机预览需内网穿透。
3. **token 过期处理**：401 时小程序要清缓存跳登录，Web 后台要跳 /login。
4. **状态枚举多**：建议早期就做 statusMap 工具（数字 → 中文 + 颜色），避免每个页面硬编码。
5. **R10-B 已强制生产配置校验**：Web 后台开发时用 dev 环境（`APP_ENV=development`），不冲突；但上线前必须确保后端 `.env` 配置正确。

---

## 8. 最终汇报

### 8.1 当前前端准备情况

| 端 | 准备度 | 说明 |
|---|---|---|
| 小程序 | 30% | 工程可启动，登录页 + 请求封装已改造，但 index 仍是 CloudBase 模板，tasks/profile 页面未创建 |
| Web 后台 | 0% | admin/ 目录不存在，需从零初始化 |

### 8.2 已有代码的复用价值

| 代码 | 复用程度 | 说明 |
|---|---|---|
| `app.js` globalData 结构 | 高 | 保留 baseUrl/token/userInfo 缓存模式 |
| `utils/request.js` | 高 | wx.request 拦截器逻辑直接复用，仅需补 /api/v1 前缀 |
| `pages/login/index.js` | 高 | wx.login → /auth/wechat-login 流程直接复用 |
| `app.json` tabBar 配置 | 中 | 保留配色，页面路径需重写 |
| CloudBase 模板代码 | 低 | 全部需清理（cloudfunctions、index 云能力展示） |

### 8.3 前端开发前必须解决的问题

1. **补后端 2 个接口**：`GET /submissions`（审核列表）、`GET /store-registrations/me`（我的注册状态）。
2. **清理 CloudBase 残留**：删除 cloudfunctions/、重写 pages/index、修正 app.json 页面注册。
3. **配置 Vite proxy**：Web 后台 /api → http://127.0.0.1:8000。
4. **确认 Q1-Q5 业务规则**：尤其是 brand_admin 只读范围、撤回机制、文件限制。

### 8.4 推荐的第一个正式开发批次

**FE-3-1：Web 后台工程初始化。**

理由：
- 无后端接口依赖（仅需 web-login + me，已实现）。
- 跑通骨架后才能并行开发品牌/门店/任务模块。
- 用真实数据驱动后续小程序开发。
- 不触碰 R10 安全整改范围。

**已停止，等待人工审核本规划报告。未经确认不开始 FE-3-1。**
