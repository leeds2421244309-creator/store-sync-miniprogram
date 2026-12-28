# StoreSync 后端测试指南

> 用途：开发联调、回归测试、新人接手的标准操作手册。
> 适用版本：后端核心接口已全部实测通过（2026-12-28）。
> 后端地址：http://127.0.0.1:8000 ｜ Swagger 文档：http://127.0.0.1:8000/docs

---

## 一、环境准备（首次或换机器时）

### 1. 安装依赖
```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
```
> 如果 venv 不存在，先建：
> ```powershell
> python -m venv .venv
> .venv\Scripts\Activate.ps1
> pip install -r requirements.txt
> ```

### 2. 确认 .env 配置
文件：`backend/.env`（已在 .gitignore 中，不入库）

| 配置项 | 当前值 | 说明 |
|---|---|---|
| DATABASE_HOST | 127.0.0.1 | |
| DATABASE_PORT | 3306 | |
| DATABASE_USER | root | |
| DATABASE_PASSWORD | （你本地的密码） | MySQL 登录密码 |
| DATABASE_NAME | storesync | |
| WECHAT_APPID | wx0337e17bc67f69a5 | 已配置 |
| WECHAT_SECRET | （已填） | 已配置，仅真 code 联调时用 |
| COS_SECRET_ID / KEY | 占位值 | **占位，真实上传时替换** |

### 3. 初始化数据库（仅首次）
```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\alembic.exe upgrade head
```
> 这会建 16 张表。如果表已存在，命令会直接跳过。

### 4. 写入种子数据（仅首次）
```powershell
.venv\Scripts\python.exe -m scripts.seed
```
> 写入 3 个角色（provider/brand_admin/store_user）+ 初始服务商账号。
> **初始账号：admin / admin123**（上线前必须改密码）

---

## 二、启动后端服务

```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

看到 `Application startup complete` 即启动成功。
- 健康检查：http://127.0.0.1:8000/api/v1/health
- Swagger 文档：http://127.0.0.1:8000/docs （**推荐用这个手动测**）

---

## 三、测试账号

| 账号 | 密码 | 角色 | 用途 |
|---|---|---|---|
| admin | admin123 | provider（服务商） | 所有 Web 后台接口 |

> 其他角色（brand_admin / store_user）目前没有初始账号，需要时手动在数据库插。

---

## 四、核心业务闭环测试（推荐顺序）

以下步骤在 Swagger（/docs）里逐个点即可，或用 PowerShell 脚本批量跑。

### 步骤 1：登录拿 token
```powershell
$loginResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/web-login" `
  -Method Post -Body '{"username":"admin","password":"admin123"}' `
  -ContentType "application/json"
$headers = @{ Authorization = "Bearer $($loginResp.data.access_token)" }
```
**预期**：返回 `access_token`，`roles: ["provider"]`

### 步骤 2：创建品牌
```powershell
$brandBody = '{"brand_name":"测试品牌","contact_name":"李四","contact_phone":"13700137000"}'
$brandResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/brands" `
  -Method Post -Body $brandBody -ContentType "application/json" -Headers $headers
$brandId = $brandResp.data.id
```
**预期**：返回 brand 对象，`id` 自增

### 步骤 3：门店提交注册申请
```powershell
$regBody = "{`"brand_id`":$brandId,`"store_name`":`"测试门店001`",`"contact_name`":`"王五`",`"phone`":`"13600136000`"}"
$regResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/store-registrations" `
  -Method Post -Body $regBody -ContentType "application/json" -Headers $headers
$regId = $regResp.data.id
```
**预期**：`status=0`（待确认）

### 步骤 4：服务商审核通过注册
```powershell
$reviewBody = '{"result":1,"comment":"ok"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/store-registrations/$regId/review" `
  -Method Post -Body $reviewBody -ContentType "application/json" -Headers $headers
```
**预期**：`status=1`（已通过），同时 stores 表和 user_relations 表自动写入

### 步骤 5：创建任务模板（草稿）
```powershell
$tmplBody = "{`"brand_id`":$brandId,`"name`":`"巡检模板`",`"description`":`"检查卫生`"}"
$tmplResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/task-templates" `
  -Method Post -Body $tmplBody -ContentType "application/json" -Headers $headers
$tmplId = $tmplResp.data.id
```
**预期**：`status=1`（草稿）

### 步骤 6：固化表单版本
```powershell
$schema = '{"fields":[{"field_key":"store_name","field_label":"门店名称","field_type":"text","required":true,"sort_order":1}]}'
$verBody = "{`"title`":`"1月巡检`",`"description`":`"拍照检查`",`"schema_json`":$schema}"
$verResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/task-templates/$tmplId/versions" `
  -Method Post -Body $verBody -ContentType "application/json" -Headers $headers
$versionId = $verResp.data.id
```
**预期**：返回 version 对象，`version_number=1`，模板状态自动变 2（已发布）

### 步骤 7：按品牌发布任务
```powershell
$pubBody = "{`"version_id`":$versionId,`"publish_type`":1}"
$pubResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/tasks/publish" `
  -Method Post -Body $pubBody -ContentType "application/json" -Headers $headers
$taskId = $pubResp.data.id
```
**预期**：自动为该品牌下所有正常门店生成 TaskAssignment

### 步骤 8：门店查看我的任务
```powershell
$myTasks = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/my-tasks" `
  -Method Get -Headers $headers
```
**预期**：返回任务列表，每条含 `schema_json`（动态表单配置）

### 步骤 9：保存草稿
```powershell
$assignmentId = $myTasks.data[0].assignment_id
$draftBody = '{"content_json":{"store_name":"测试门店001"}}'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/my-tasks/$assignmentId/draft" `
  -Method Put -Body $draftBody -ContentType "application/json" -Headers $headers
```
**预期**：任务分配状态变为 2（草稿中）

### 步骤 10：正式提交
```powershell
$submitBody = '{"content_json":{"store_name":"测试门店001","photo":"https://example.com/a.jpg"}}'
$submitResp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/my-tasks/$assignmentId/submit" `
  -Method Post -Body $submitBody -ContentType "application/json" -Headers $headers
$submissionId = $submitResp.data.id
```
**预期**：`status=1`（待审核），任务分配状态变为 3（待审核）

### 步骤 11：服务商审核通过
```powershell
$reviewBody = '{"result":1,"comment":"通过"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/submissions/$submissionId/review" `
  -Method Post -Body $reviewBody -ContentType "application/json" -Headers $headers
```
**预期**：提交状态变 2（通过），任务分配状态变 5（已完成）

### 步骤 12：查看工作台统计
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/dashboard/overview" -Method Get -Headers $headers
```
**预期**：返回 brand_total / store_total / pending_registrations / active_tasks / pending_submissions / task_status_breakdown

---

## 五、已实测通过的接口清单

| 模块 | 接口 | 方法 | 路径 |
|---|---|---|---|
| 认证 | Web 登录 | POST | /api/v1/auth/web-login |
| 认证 | 微信登录 | POST | /api/v1/auth/wechat-login |
| 认证 | 当前用户 | GET | /api/v1/auth/me |
| 品牌 | 创建品牌 | POST | /api/v1/brands |
| 品牌 | 品牌列表 | GET | /api/v1/brands |
| 品牌 | 品牌详情 | GET | /api/v1/brands/{id} |
| 品牌 | 更新品牌 | PUT | /api/v1/brands/{id} |
| 品牌 | 删除品牌 | DELETE | /api/v1/brands/{id} |
| 门店注册 | 提交申请 | POST | /api/v1/store-registrations |
| 门店注册 | 我的申请 | GET | /api/v1/store-registrations/my |
| 门店注册 | 申请列表 | GET | /api/v1/store-registrations |
| 门店注册 | 审核 | POST | /api/v1/store-registrations/{id}/review |
| 任务模板 | 创建模板 | POST | /api/v1/task-templates |
| 任务模板 | 模板列表 | GET | /api/v1/task-templates |
| 任务模板 | 创建版本 | POST | /api/v1/task-templates/{id}/versions |
| 任务模板 | 版本列表 | GET | /api/v1/task-templates/{id}/versions |
| 任务发布 | 发布任务 | POST | /api/v1/tasks/publish |
| 任务发布 | 任务列表 | GET | /api/v1/tasks |
| 任务发布 | 门店分配 | GET | /api/v1/tasks/{id}/assignments |
| 门店任务 | 我的任务 | GET | /api/v1/my-tasks |
| 门店任务 | 草稿获取 | GET | /api/v1/my-tasks/{id}/draft |
| 门店任务 | 草稿保存 | PUT | /api/v1/my-tasks/{id}/draft |
| 门店任务 | 正式提交 | POST | /api/v1/my-tasks/{id}/submit |
| 门店任务 | 提交历史 | GET | /api/v1/my-tasks/{id}/submissions |
| 审核 | 审核提交 | POST | /api/v1/submissions/{id}/review |
| 工作台 | 数据概览 | GET | /api/v1/dashboard/overview |

---

## 六、暂未实现 / 待联调的接口

| 接口 | 状态 | 阻塞原因 |
|---|---|---|
| 文件上传授权（STS 凭证） | 代码骨架已有，路由未挂 | 需要真实 COS 配置（占位值已填，发布前替换） |
| 小程序真 code 联调 | 代码已写，配置已生效 | 需要前端小程序调 wx.login 拿真 code |
| 品牌管理员只读权限细化 | 后端 web_guard 已落地 | 前端菜单级控制待做 |
| API-04 用户与组织权限 | 未做 | 非核心，可后补 |

---

## 七、常见问题排查

| 现象 | 原因 | 解决 |
|---|---|---|
| 启动报 `ModuleNotFoundError: jwt` | venv 缺包 | `.venv\Scripts\pip install pyjwt httpx` |
| 登录报 1045 Access denied | .env 密码不对 | 核对 backend/.env 的 DATABASE_PASSWORD |
| 登录返回 200 但 roles 为空 | 用户没绑角色 | 重跑 `python -m scripts.seed` |
| 中文显示成 `????` | PowerShell 控制台编码 | 不影响数据库，前端联调不会有这问题 |
| 端口被占用 | 8000 已被占 | 换端口：`--port 8001` |
| 改了代码没生效 | uvicorn 没开 --reload | 启动时加 `--reload` 参数 |

---

## 八、数据重置（开发期常用）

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
