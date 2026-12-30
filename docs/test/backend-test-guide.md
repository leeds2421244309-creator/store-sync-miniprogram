# StoreSync 后端测试指南（Swagger 手动点击版）

> 用途：R1–R7 安全修复后，在浏览器 Swagger UI 里手动随机测试。
> 适用版本：R1–R7 已全部完成（2026-12-30）。
> 后端地址：http://127.0.0.1:8000 ｜ Swagger 文档：http://127.0.0.1:8000/docs
> 自动化测试基线：78 passed, 1 xfailed

---

## 一、环境准备

### 1. 安装依赖
```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 确认 .env 配置
文件：`backend/.env`

| 配置项 | 说明 |
|---|---|
| DATABASE_HOST | 127.0.0.1 |
| DATABASE_PORT | 3306 |
| DATABASE_USER | root |
| DATABASE_PASSWORD | 你的本地 MySQL 密码 |
| DATABASE_NAME | storesync（开发库） |
| WECHAT_APPID / WECHAT_SECRET | 已配置 |
| COS_* | 占位值，文件上传未实现，暂不影响 |

### 3. 初始化数据库（仅首次）
```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\alembic.exe upgrade head
```

### 4. 写入种子数据（仅首次）
```powershell
.venv\Scripts\python.exe -m scripts.seed
```
> 写入 3 个角色（provider / brand_admin / store_user）+ 初始服务商账号。
> **初始账号：admin / admin123**（上线前必须改密码）

---

## 二、启动后端服务

```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

看到 `Application startup complete` 即启动成功。

打开浏览器访问 Swagger 文档：**http://127.0.0.1:8000/docs**

---

## 三、测试账号准备

### 3.1 初始账号（种子数据已有）

| 账号 | 密码 | 角色 | 用途 |
|---|---|---|---|
| admin | admin123 | provider（服务商） | Web 后台所有接口 |

### 3.2 手动创建测试账号

R1–R7 测试需要 brand_admin 和 store_user 账号。种子数据不包含这些账号，需要手动在 MySQL 中插入。

**在 MySQL Workbench 或 mysql 命令行中执行以下 SQL**（先 `USE storesync;`）：

```sql
-- 查看现有角色（确认 3 个角色都存在）
SELECT id, role_code FROM roles;

-- 生成密码哈希：在 PowerShell 中执行下面命令，把输出的哈希值替换到下面的 SQL 中
-- .venv\Scripts\python.exe -c "from app.core.security import hash_password; print(hash_password('pass123'))"

-- 创建品牌管理员账号
INSERT INTO users (username, password_hash, status, is_deleted)
VALUES ('brand_admin_test', '粘贴上面生成的哈希值', 1, 0);

-- 关联 brand_admin 角色
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r
WHERE u.username = 'brand_admin_test' AND r.role_code = 'brand_admin';

-- 创建门店用户账号
INSERT INTO users (username, password_hash, status, is_deleted)
VALUES ('store_user_test', '粘贴上面生成的哈希值', 1, 0);

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r
WHERE u.username = 'store_user_test' AND r.role_code = 'store_user';
```

### 3.3 最终测试账号表

| 账号 | 密码 | 角色 | 用途 |
|---|---|---|---|
| admin | admin123 | provider | 服务商操作 |
| brand_admin_test | pass123 | brand_admin | 品牌管理员（只读） |
| store_user_test | pass123 | store_user | 门店用户 |

---

## 四、Swagger UI 基本操作（必读）

### 4.1 如何在 Swagger 里登录拿 token

1. 在 Swagger 页面找到 `POST /api/v1/auth/web-login` 接口
2. 点击 **Try it out**（右上角按钮）
3. 在 Request body 里填入：
   ```json
   {"username": "admin", "password": "admin123"}
   ```
4. 点击 **Execute**
5. 在 Response body 里找到 `access_token`，**复制这个值**

### 4.2 如何把 token 加到请求头里

1. 在 Swagger 页面右上角点击 **Authorize** 按钮（锁图标）
2. 在弹出框里输入：`Bearer 粘贴你复制的access_token`
3. 点击 **Authorize** → **Close**
4. 之后所有接口请求都会自动带上这个 token

### 4.3 切换账号测试

1. 先点 **Authorize** → 弹出框里点 **Logout**（清除旧 token）
2. 重新调 `web-login` 用新账号登录
3. 复制新的 access_token，再 **Authorize** 填入

> **建议**：准备 3 个浏览器标签页，分别登录 provider / brand_admin / store_user，切换测试时直接切标签页。

---

## 五、核心业务闭环测试（Swagger 点击版）

> 以下按顺序在 Swagger 里点击，每一步记录返回的 ID 供下一步使用。

### 步骤 1：登录拿 token（provider）

- **接口**：`POST /api/v1/auth/web-login`
- **请求体**：`{"username":"admin","password":"admin123"}`
- **操作**：Try it out → Execute → 复制 access_token → Authorize 填入
- **预期**：`code=200`，返回 `access_token` 和 `roles: ["provider"]`

### 步骤 2：创建品牌 A

- **接口**：`POST /api/v1/brands`
- **请求体**：
  ```json
  {"brand_name":"测试品牌A","contact_name":"李四","contact_phone":"13700137000"}
  ```
- **预期**：`code=200`，返回 brand 对象，**记录 data.id（品牌A的ID）**

### 步骤 3：创建品牌 B（R1 隔离测试用）

- **接口**：`POST /api/v1/brands`
- **请求体**：
  ```json
  {"brand_name":"测试品牌B","contact_name":"赵六","contact_phone":"13700137001"}
  ```
- **预期**：`code=200`，**记录 data.id（品牌B的ID）**

### 步骤 4：门店提交注册申请（用 store_user 账号）

> 先 Logout，用 `store_user_test / pass123` 重新登录拿 token，Authorize 填入。

- **接口**：`POST /api/v1/store-registrations`
- **请求体**：
  ```json
  {"brand_id": 品牌A的ID, "store_name":"测试门店001","contact_name":"王五","phone":"13600136000","address":"测试地址"}
  ```
- **预期**：`code=200`，`status=0`（待确认），**记录 data.id（注册申请ID）**

### 步骤 5：服务商审核通过注册

> 切回 provider 账号（admin），重新登录。

- **接口**：`POST /api/v1/store-registrations/{reg_id}/review`
- **路径参数**：reg_id = 步骤4 记录的注册申请ID
- **请求体**：`{"result":1,"comment":"ok"}`
- **预期**：`code=200`，`status=1`（已通过）

### 步骤 6：创建任务模板

- **接口**：`POST /api/v1/task-templates`
- **请求体**：
  ```json
  {"brand_id": 品牌A的ID, "name":"巡检模板","description":"检查卫生"}
  ```
- **预期**：`code=200`，`status=1`（草稿），**记录 data.id（模板ID）**

### 步骤 7：固化表单版本

- **接口**：`POST /api/v1/task-templates/{template_id}/versions`
- **路径参数**：template_id = 步骤6 记录的模板ID
- **请求体**：
  ```json
  {"title":"1月巡检","description":"拍照检查","schema_json":{"fields":[{"field_key":"store_name","field_label":"门店名称","field_type":"text","required":true,"sort_order":1}]}}
  ```
- **预期**：`code=200`，`version_number=1`，模板状态变 2（已发布），**记录 data.id（版本ID）**

### 步骤 8：按品牌发布任务

- **接口**：`POST /api/v1/tasks/publish`
- **请求体**：
  ```json
  {"version_id": 步骤7记录的版本ID, "publish_type":1}
  ```
- **预期**：`code=200`，自动为品牌 A 下所有正常门店生成 TaskAssignment，**记录 data.id（任务ID）**

### 步骤 9：门店查看我的任务（用 store_user 账号）

> 切回 store_user 账号（store_user_test）。

- **接口**：`GET /api/v1/my-tasks`
- **预期**：`code=200`，返回任务列表，**记录 data[0].assignment_id（分配ID）**

### 步骤 10：保存草稿

- **接口**：`PUT /api/v1/my-tasks/{assignment_id}/draft`
- **路径参数**：assignment_id = 步骤9 记录的分配ID
- **请求体**：
  ```json
  {"content_json":{"store_name":"测试门店001"}}
  ```
- **预期**：`code=200`，任务分配状态变为 2（草稿中）

### 步骤 11：正式提交

- **接口**：`POST /api/v1/my-tasks/{assignment_id}/submit`
- **路径参数**：assignment_id = 步骤9 记录的分配ID
- **请求体**：
  ```json
  {"content_json":{"store_name":"测试门店001","photo":"https://example.com/a.jpg"}}
  ```
- **预期**：`code=200`，`status=1`（待审核），**记录 data.id（提交记录ID）**

### 步骤 12：服务商审核通过（切回 provider）

- **接口**：`POST /api/v1/submissions/{submission_id}/review`
- **路径参数**：submission_id = 步骤11 记录的提交记录ID
- **请求体**：`{"result":1,"comment":"通过"}`
- **预期**：`code=200`，提交状态变 2（通过），任务分配状态变 5（已完成）

### 步骤 13：查看工作台统计

- **接口**：`GET /api/v1/dashboard/overview`
- **预期**：`code=200`，返回 brand_total / store_total / pending_registrations / active_tasks / pending_submissions

---

## 六、R1–R7 安全修复专项测试（Swagger 点击版）

> 以下每个测试用例都是**独立的**，可以随机打乱顺序测。建议每个用例都记录实际返回的 `code` 和 `message`。

### R1：品牌管理员数据隔离

**前置准备**：先在 MySQL 给 brand_admin_test 关联品牌 A：
```sql
INSERT INTO user_relations (user_id, brand_id, relation_type)
SELECT u.id, b.id, 'brand_admin'
FROM users u, brands b
WHERE u.username = 'brand_admin_test' AND b.brand_name = '测试品牌A';
```

| 用例 | 操作 | 预期 |
|---|---|---|
| R1-1 | brand_admin 登录 → `GET /api/v1/brands` | `code=200`，只返回"测试品牌A"，不返回"测试品牌B" |
| R1-2 | brand_admin 登录 → `GET /api/v1/brands/{品牌B的ID}` | `code=403`（无权访问其他品牌） |
| R1-3 | brand_admin 登录 → `GET /api/v1/task-templates` | `code=200`，只返回品牌A的模板 |

### R2：门店级 IDOR 修复

| 用例 | 操作 | 预期 |
|---|---|---|
| R2-1 | store_user 登录 → `GET /api/v1/my-tasks/99999/draft`（用不存在的 ID） | `code=404`（任务不存在或不属于当前用户） |
| R2-2 | store_user 登录 → `POST /api/v1/my-tasks/99999/submit` | `code=404` |
| R2-3 | store_user 登录 → `GET /api/v1/my-tasks/99999/submissions` | `code=404` |

> 如果你有第二个门店用户，也可以用第二个用户的 assignment_id 来测跨门店访问，预期同样是 404。

### R3：跨品牌任务发布修复

| 用例 | 操作 | 预期 |
|---|---|---|
| R3-1 | provider 登录 → `POST /api/v1/tasks/publish`，用品牌B的 version_id | `code=400` 或 403（跨品牌发布被拒绝） |

### R4：审核状态机修复

> 先用步骤 11 产生一个 submission_id（status=1 待审核），然后：

| 用例 | 操作 | 预期 |
|---|---|---|
| R4-1 | provider 登录 → 对已通过的提交再次 `POST /submissions/{id}/review`（result=1） | `code=400`（非待审核状态不能审核） |
| R4-2 | provider 登录 → `POST /submissions/{id}/review`，body 为 `{"result":2,"comment":""}` | `code=400`（退回必须填原因） |

### R6：JWT 角色实时同步

> 这个测试需要配合 MySQL 操作：

| 步骤 | 操作 | 预期 |
|---|---|---|
| R6-1 | store_user 登录拿 token → `GET /api/v1/my-tasks` | `code=200` |
| R6-2 | 在 MySQL 撤销角色：`DELETE FROM user_roles WHERE user_id=(SELECT id FROM users WHERE username='store_user_test');` | - |
| R6-3 | **不重新登录**，用原 token 再调 `GET /api/v1/my-tasks` | `code=403`（角色已撤销，旧 token 失去权限） |
| R6-4 | 在 MySQL 恢复角色：`INSERT INTO user_roles (user_id, role_id) SELECT u.id, r.id FROM users u, roles r WHERE u.username='store_user_test' AND r.role_code='store_user';` | - |
| R6-5 | 用原 token 再调 `GET /api/v1/my-tasks` | `code=200`（角色恢复，token 重新有权限） |

### R7：门店端接口角色权限加固

> 这是**最值得随机点的部分**。切换不同账号调用同一接口，看是否符合预期。

| 用例 | 账号 | 接口 | 预期 |
|---|---|---|---|
| R7-1 | provider | `POST /api/v1/store-registrations` | `code=403`（"管理后台账号不能提交门店注册申请"） |
| R7-2 | brand_admin | `POST /api/v1/store-registrations` | `code=403` |
| R7-3 | store_user | `POST /api/v1/store-registrations` | `code=200`（允许） |
| R7-4 | provider | `GET /api/v1/my-tasks` | `code=403`（"请使用门店账号访问"） |
| R7-5 | brand_admin | `GET /api/v1/my-tasks` | `code=403` |
| R7-6 | store_user | `GET /api/v1/my-tasks` | `code=200`（允许） |
| R7-7 | provider | `POST /api/v1/brands`（创建品牌） | `code=200`（provider 可以写） |
| R7-8 | brand_admin | `POST /api/v1/brands`（创建品牌） | `code=403`（"品牌管理员为只读角色"） |
| R7-9 | brand_admin | `GET /api/v1/brands`（品牌列表） | `code=200`（可读，仅自己品牌） |
| R7-10 | store_user | `GET /api/v1/brands`（品牌列表） | `code=403`（门店用户不能访问后台） |

---

## 七、权限规则速查表（随机测试对照）

> 用这个表随机挑接口、随机切账号，看返回的 code 是否符合预期。

| 接口 | provider | brand_admin | store_user | 无角色新用户 |
|---|---|---|---|---|
| `POST /brands`（创建品牌） | ✅ 200 | ❌ 403 | ❌ 403 | ❌ 401 |
| `GET /brands`（品牌列表） | ✅ 200 | ✅ 200（仅自己品牌） | ❌ 403 | ❌ 401 |
| `POST /task-templates`（创建模板） | ✅ 200 | ❌ 403 | ❌ 403 | ❌ 401 |
| `POST /tasks/publish`（发布任务） | ✅ 200 | ❌ 403 | ❌ 403 | ❌ 401 |
| `POST /store-registrations`（提交注册） | ❌ 403 | ❌ 403 | ✅ 200 | ✅ 200 |
| `POST /store-registrations/{id}/review`（审核注册） | ✅ 200 | ❌ 403 | ❌ 403 | ❌ 401 |
| `GET /my-tasks`（我的任务） | ❌ 403 | ❌ 403 | ✅ 200 | ❌ 403 |
| `PUT /my-tasks/{id}/draft`（保存草稿） | ❌ 403 | ❌ 403 | ✅ 200 | ❌ 403 |
| `POST /my-tasks/{id}/submit`（正式提交） | ❌ 403 | ❌ 403 | ✅ 200 | ❌ 403 |
| `POST /submissions/{id}/review`（审核提交） | ✅ 200 | ❌ 403 | ❌ 403 | ❌ 401 |
| `GET /dashboard/overview`（工作台） | ✅ 200 | ✅ 200（仅自己品牌） | ❌ 403 | ❌ 401 |

---

## 八、已实测通过的接口清单

| 模块 | 接口 | 方法 | 路径 | 权限守卫 |
|---|---|---|---|---|
| 认证 | Web 登录 | POST | /api/v1/auth/web-login | 公开 |
| 认证 | 微信登录 | POST | /api/v1/auth/wechat-login | 公开 |
| 认证 | 当前用户 | GET | /api/v1/auth/me | get_current_user |
| 品牌 | 创建品牌 | POST | /api/v1/brands | web_guard（写=provider） |
| 品牌 | 品牌列表 | GET | /api/v1/brands | web_guard（读=provider+brand_admin） |
| 品牌 | 品牌详情 | GET | /api/v1/brands/{id} | web_guard + R1 隔离 |
| 品牌 | 更新品牌 | PUT | /api/v1/brands/{id} | web_guard（写=provider） |
| 品牌 | 删除品牌 | DELETE | /api/v1/brands/{id} | web_guard（写=provider） |
| 门店注册 | 提交申请 | POST | /api/v1/store-registrations | require_store_applicant（R7） |
| 门店注册 | 我的申请 | GET | /api/v1/store-registrations/my | get_current_user |
| 门店注册 | 申请列表 | GET | /api/v1/store-registrations | web_guard + R1 隔离 |
| 门店注册 | 审核 | POST | /api/v1/store-registrations/{id}/review | web_guard（写=provider） |
| 任务模板 | 创建模板 | POST | /api/v1/task-templates | require_provider |
| 任务模板 | 模板列表 | GET | /api/v1/task-templates | web_guard + R1 隔离 |
| 任务模板 | 创建版本 | POST | /api/v1/task-templates/{id}/versions | require_provider |
| 任务模板 | 版本列表 | GET | /api/v1/task-templates/{id}/versions | web_guard |
| 任务发布 | 发布任务 | POST | /api/v1/tasks/publish | require_provider |
| 任务发布 | 任务列表 | GET | /api/v1/tasks | web_guard + R1 隔离 |
| 任务发布 | 门店分配 | GET | /api/v1/tasks/{id}/assignments | web_guard + R1 隔离 |
| 门店任务 | 我的任务 | GET | /api/v1/my-tasks | require_store_user（R7） |
| 门店任务 | 草稿获取 | GET | /api/v1/my-tasks/{id}/draft | require_store_user（R7） |
| 门店任务 | 草稿保存 | PUT | /api/v1/my-tasks/{id}/draft | require_store_user（R7） |
| 门店任务 | 正式提交 | POST | /api/v1/my-tasks/{id}/submit | require_store_user（R7） |
| 门店任务 | 提交历史 | GET | /api/v1/my-tasks/{id}/submissions | require_store_user（R7） |
| 审核 | 审核提交 | POST | /api/v1/submissions/{id}/review | web_guard（写=provider） |
| 工作台 | 数据概览 | GET | /api/v1/dashboard/overview | web_guard + R1 隔离 |

---

## 九、暂未实现 / 待联调的接口

| 接口 | 状态 | 说明 |
|---|---|---|
| 文件上传授权（STS 凭证） | 代码骨架已有，路由未挂 | R8 审计完成，上线前需实现 |
| 文件下载/预览 | 未实现 | R8 审计完成，上线前需实现 |
| 小程序真 code 联调 | 代码已写 | 需要小程序调 wx.login 拿真 code |

---

## 十、常见问题排查

| 现象 | 原因 | 解决 |
|---|---|---|
| Swagger 里点 Execute 报 401 | 没 Authorize 或 token 过期 | 重新登录拿 token，Authorize 填入 |
| 登录报 1045 Access denied | .env 密码不对 | 核对 backend/.env 的 DATABASE_PASSWORD |
| 登录返回 200 但 roles 为空 | 用户没绑角色 | 检查 user_roles 表，或重跑 `python -m scripts.seed` |
| brand_admin 登录后看不到任何品牌 | 没关联品牌 | 在 user_relations 表插入 brand_admin 关联 |
| store_user 调用接口报 403 | 角色不对或多角色 | 检查 user_roles 表，确保只有 store_user |
| 端口被占用 | 8000 已被占 | 换端口：`--port 8001` |
| 改了代码没生效 | uvicorn 没开 --reload | 启动时加 `--reload` 参数 |
| Swagger 页面打不开 | 后端没启动 | 先跑 uvicorn 命令 |

---

## 十一、数据重置（开发期常用）

> ⚠️ **外键风险说明**：当前 Model 层只建索引不建数据库级外键约束（设计原则），所以以下 DELETE 顺序倒序删除即可。

想从头测试时，清空所有业务数据但保留表结构：

```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\python.exe -c "
import sys; sys.path.insert(0, '.')
from app.db.session import engine
from sqlalchemy import text
conn = engine.connect()
for t in ['operation_logs','reviews','submission_files','submissions','submission_drafts',
          'task_assignments','tasks','task_template_versions','task_templates',
          'store_registrations','user_relations','stores','user_roles','users','brands','roles']:
    conn.execute(text(f'DELETE FROM {t}'))
conn.commit()
print('CLEARED')
"
.venv\Scripts\python.exe -m scripts.seed
```

> 重置后需要重新手动创建 brand_admin_test 和 store_user_test 账号（见第三节）。
