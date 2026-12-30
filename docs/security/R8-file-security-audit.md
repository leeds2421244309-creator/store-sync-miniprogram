# StoreSync R8：文件上传与文件访问安全专项审计报告

> 审计日期：2026-12-30
> 审计范围：后端、小程序、Web 管理后台
> 审计方式：只读代码审查，不修改任何代码、不连接数据库
> 基线状态：R1–R7 已完成，78 passed, 1 xfailed

---

## 1. 当前文件业务架构

### 已实现

| 模块 | 状态 | 说明 |
|---|---|---|
| `SubmissionFile` 模型 | ✅ 已建表 | [models/submission.py:65-83](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py#L65-L83)，含 submission_id、object_key、file_name、file_type、file_size、mime_type 字段 |
| `cos_service.build_object_key()` | ✅ 已实现 | [services/cos_service.py:22-26](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L22-L26)，生成 `{business_type}/{store_id}/{yyyymmdd}/{uuid}{ext}` |
| `cos_service.validate_file()` | ✅ 已实现 | [services/cos_service.py:29-42](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L29-L42)，校验扩展名和大小 |
| COS 配置项 | ✅ 已定义 | [core/config.py:27-31](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L27-L31)，COS_SECRET_ID/KEY/BUCKET/REGION/DOMAIN |

### 未实现（仅有骨架或占位）

| 模块 | 状态 | 说明 |
|---|---|---|
| 文件上传 API 路由 | ❌ 未实现 | [api/v1/__init__.py:18-19](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L18-L19)，路由被注释掉，无 `files.py` 文件 |
| `cos_service.get_upload_credentials()` | ❌ 占位实现 | [services/cos_service.py:45-56](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L45-L56)，返回 `security_token: None`，未接入腾讯云 STS SDK |
| 文件下载/预览 API | ❌ 未实现 | 无任何下载或预览接口 |
| 文件删除 API | ❌ 未实现 | 无文件删除接口 |
| `submit_task` 创建 SubmissionFile | ❌ 未实现 | [services/submission_service.py:106-136](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L106-L136)，只处理 content_json，不创建文件记录 |
| 文件元数据写入 Service | ❌ 未实现 | 无任何 Service 代码写入 SubmissionFile 表 |
| 小程序端文件上传 | ❌ 未实现 | [miniprogram/pages/index/index.js:57](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/miniprogram/miniprogram/pages/index/index.js#L57)，是微信云开发模板代码，`showItem: false` 不显示，非业务实现 |
| Web 管理后台 | ❌ 未实现 | `admin/` 目录为空 |

**结论**：文件上传功能处于"数据库表已建、工具函数已写、API 路由未挂载、COS 未接入"的阶段。**当前没有任何文件上传/下载/访问接口可以被调用**。

---

## 2. 文件业务流程图

```mermaid
flowchart TD
    A[用户选择文件] --> B{后端授权接口}
    B -->|❌ 未实现| C[申请上传凭证]
    C --> D{STS 临时凭证}
    D -->|❌ 占位实现 security_token=None| E[上传到 COS]
    E --> F{后端保存文件元数据}
    F -->|❌ 未实现| G[SubmissionFile 记录]
    G --> H{文件关联提交}
    H -->|❌ 未实现| I[用户预览/下载]
    I -->|❌ 未实现| J[文件删除]

    style B fill:#f99,color:#333
    style D fill:#f99,color:#333
    style F fill:#f99,color:#333
    style H fill:#f99,color:#333
    style I fill:#f99,color:#333
    style J fill:#f99,color:#333
```

**当前实际可走通的链路**：无。从"用户选择文件"到"后端授权"这一步就断了。

---

## 3. 文件相关接口清单

| 接口 | HTTP 方法 | 权限依赖 | Service | 文件归属校验 | 状态 |
|---|---|---|---|---|---|
| `/api/v1/files/upload-credential` | - | - | - | - | ❌ 未实现（路由被注释） |
| `/api/v1/files/{file_id}` | - | - | - | - | ❌ 未实现 |
| `/api/v1/files/{file_id}/download` | - | - | - | - | ❌ 未实现 |
| `/api/v1/submissions/{submission_id}/files` | - | - | - | - | ❌ 未实现 |

**当前无任何文件接口可调用**。

---

## 4. 安全风险清单

### R8-001：文件上传 API 未挂载，无越权风险（信息级）

- **风险编号**：R8-001
- **风险等级**：P3（信息级）
- **涉及文件**：[api/v1/__init__.py:18-19](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L18-L19)
- **具体问题**：文件路由被注释，无文件接口可调用
- **可利用场景**：无——当前无法通过 API 上传或访问文件
- **可能造成的影响**：无实际风险，但功能不完整
- **建议修复方案**：上线前实现完整文件接口（见第 5 节）
- **是否已有测试覆盖**：否（无测试可写）

### R8-002：`validate_file()` 只校验扩展名，不校验 MIME 类型和文件内容

- **风险编号**：R8-002
- **风险等级**：P2（中风险，当前不可利用，但上线后需修复）
- **涉及文件**：[services/cos_service.py:29-42](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L29-L42)
- **具体问题**：`validate_file()` 只通过 `os.path.splitext(filename)` 取扩展名，不校验 MIME 类型、不校验文件内容魔数（magic number）
- **可利用场景**：上线后，用户可以上传一个 `.jpg` 扩展名的可执行文件，后端校验通过，但实际是恶意文件
- **可能造成的影响**：恶意文件伪装成图片上传，存储到 COS 后被其他用户下载执行
- **建议修复方案**：
  1. 增加 MIME 类型校验（同时校验扩展名和 Content-Type）
  2. 上线 COS 接入后，用 `filetype` 库或 magic number 校验文件真实内容
- **是否已有测试覆盖**：否

### R8-003：`build_object_key()` 依赖客户端传入的 filename 扩展名

- **风险编号**：R8-003
- **风险等级**：P2（中风险）
- **涉及文件**：[services/cos_service.py:22-26](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L22-L26)
- **具体问题**：`ext = os.path.splitext(filename)[1].lower()`，filename 来自客户端。虽然用 uuid 生成文件名主体，但扩展名直接来自客户端传入
- **可利用场景**：上线后，客户端传入 `filename = "evil.php"`，生成的 object_key 为 `image/1/20261230/{uuid}.php`。如果 COS Bucket 配置了 PHP 解析，可能导致代码执行
- **可能造成的影响**：上传恶意脚本到 COS，通过 Bucket 配置触发执行
- **建议修复方案**：
  1. object_key 的扩展名应该由后端根据校验通过的 file_type 决定，不直接使用客户端传入的扩展名
  2. 例如：`file_type == "image"` → 强制使用 `.jpg` 或 `.png`
- **是否已有测试覆盖**：否

### R8-004：`get_upload_credentials()` 返回 `security_token: None`，无实际 STS 凭证

- **风险编号**：R8-004
- **风险等级**：P3（信息级，当前是占位实现）
- **涉及文件**：[services/cos_service.py:45-56](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L45-L56)
- **具体问题**：STS 临时凭证未实现，返回 `security_token: None`
- **可利用场景**：无——当前此函数无调用方
- **可能造成的影响**：上线前必须实现真实 STS 逻辑
- **建议修复方案**：接入腾讯云 STS SDK，签发最小权限临时凭证（见第 5 节）
- **是否已有测试覆盖**：否

### R8-005：SubmissionFile 表无删除级联，业务删除后文件残留

- **风险编号**：R8-005
- **风险等级**：P2（中风险，当前表无数据）
- **涉及文件**：[models/submission.py:65-83](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py#L65-L83)
- **具体问题**：SubmissionFile 有 `is_deleted` 软删除字段，但 Submission 软删除时不会级联软删除 SubmissionFile。如果 Submission 被软删除，SubmissionFile 记录仍存在
- **可利用场景**：上线后，审核员删除一条 submission（软删除），但关联的 SubmissionFile 记录仍在数据库中。如果未来实现文件访问接口时只校验 submission_id 不校验 submission 的 is_deleted，可能访问到已删除提交的文件
- **可能造成的影响**：已删除提交的文件被越权访问
- **建议修复方案**：
  1. 文件访问接口必须同时校验 submission.is_deleted == 0
  2. Submission 软删除时级联软删除 SubmissionFile
- **是否已有测试覆盖**：否

### R8-006：SubmissionFile 表无 user_id 或 store_id 字段，归属校验需通过 Submission 间接查询

- **风险编号**：R8-006
- **风险等级**：P2（中风险，设计层面）
- **涉及文件**：[models/submission.py:65-83](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py#L65-L83)
- **具体问题**：SubmissionFile 只有 `submission_id` 外键，没有 `user_id` 或 `store_id` 字段。文件归属校验必须通过 `Submission → Assignment → Task → Brand` 链路间接查询
- **可利用场景**：上线后，文件访问接口如果直接通过 `file_id` 查询 SubmissionFile 而不 join Submission/Assignment/Task 校验归属，就会越权
- **可能造成的影响**：通过修改 file_id 访问其他门店的文件
- **建议修复方案**：
  1. 文件访问接口必须 join Submission → Assignment → Task 校验归属
  2. 参考 R2 的 `_get_my_assignment()` 模式，在 Service 层强制归属校验
- **是否已有测试覆盖**：否

---

## 5. COS 上线前安全要求

以下是上线前必须满足的安全设计要求（当前 COS 未接入，这些是未来接入时的硬性要求）：

### 5.1 STS 临时凭证

| 要求 | 说明 |
|---|---|
| 最小权限原则 | 临时凭证只能操作用户所属 store_id 路径下的文件 |
| 限制操作类型 | 只允许 `cos:PutObject`，不允许 `cos:GetObject`、`cos:DeleteObject` |
| 限制对象路径 | `resource` 限定为 `arn:aws-cn:cos:{region}:{appid}:{bucket}/{store_id}/*` |
| 限制有效期 | 临时凭证有效期 ≤ 15 分钟 |
| 不返回 SecretKey | 后端只返回临时凭证（SecretId + SecretKey + Token），不返回永久 SecretKey |

### 5.2 object_key 安全

| 要求 | 说明 |
|---|---|
| 后端生成 object_key | 禁止客户端传入 object_key 或路径 |
| 扩展名由后端决定 | 不直接使用客户端传入的扩展名，根据 file_type 强制指定 |
| uuid 文件名 | 使用 uuid 生成文件名主体，避免文件名冲突和覆盖 |
| 路径隔离 | object_key 包含 store_id，确保不同门店文件路径隔离 |

### 5.3 Bucket 安全

| 要求 | 说明 |
|---|---|
| 私有读写 | Bucket 设置为私有读写，不公开 |
| 通过临时签名 URL 访问 | 文件下载必须通过后端签发临时签名 URL（有效期 ≤ 5 分钟） |
| 禁止公共读 | 不允许任何对象公共可读 |

### 5.4 文件校验

| 要求 | 说明 |
|---|---|
| 扩展名 + MIME 双重校验 | 同时校验扩展名和 Content-Type |
| 文件内容魔数校验 | 上线后用 `filetype` 库校验文件真实内容 |
| 大小限制 | 图片 ≤ 5MB，视频 ≤ 50MB |
| 文件数量限制 | 每次提交最多 10 个文件 |

---

## 6. 测试覆盖情况

### 现有测试

| 测试 | 覆盖情况 |
|---|---|
| 文件上传 | ❌ 未覆盖（无实现） |
| 文件下载/预览 | ❌ 未覆盖（无实现） |
| 文件归属校验 | ❌ 未覆盖（无实现） |
| 未登录上传文件 | ❌ 未覆盖 |
| 非法角色上传文件 | ❌ 未覆盖 |
| 门店 A 访问门店 B 文件 | ❌ 未覆盖 |
| 修改 file_id 越权读取 | ❌ 未覆盖 |
| 上传超大文件 | ❌ 未覆盖 |
| 上传伪造 MIME 类型文件 | ❌ 未覆盖 |

### 建议新增测试（上线文件接口后）

1. 未登录用户申请上传凭证 → 401
2. provider 申请上传凭证 → 403（provider 不是门店用户）
3. brand_admin 申请上传凭证 → 403
4. store_user 申请上传凭证 → 200，返回的 object_key 包含正确 store_id
5. 门店 A 的 store_user 访问门店 B 的文件 → 403/404
6. 修改 file_id 访问其他门店文件 → 404（通过 R2 的归属校验）
7. 上传超过大小限制的文件 → 400
8. 上传不允许的扩展名 → 400
9. 上传伪造 MIME 类型（.jpg 扩展名但 Content-Type 为 application/exe）→ 400
10. 已软删除 Submission 的文件 → 404

---

## 7. 最终结论

### 是否存在真实文件越权访问风险？

**否**。当前文件上传/下载接口**完全未实现**（路由被注释），没有任何文件接口可以被调用。SubmissionFile 表已建但无任何代码写入或读取。

### 是否存在上传权限绕过？

**否**。无上传接口可调用。

### 是否存在敏感凭证泄露？

**否**。COS_SECRET_ID/KEY 只在后端 `.env` 和 `config.py` 中，小程序端和 Web 管理后台**无任何 COS 凭证代码**（admin 目录为空，小程序端无业务上传代码）。`.env.example` 中 COS 凭证为空模板。

### 是否可以进入下一阶段开发？

**可以进入文件接口开发阶段**，但必须满足以下条件：

1. 文件接口必须挂载到 `/api/v1/files` 路由
2. 上传凭证申请必须走 `require_store_user` 守卫（R7 已加固）
3. 文件访问必须通过 Service 层 join Submission → Assignment → Task 校验归属（参考 R2 模式）
4. STS 临时凭证必须实现最小权限（限制 store_id 路径、15 分钟有效期）
5. object_key 必须由后端生成，扩展名由后端决定

### 哪些问题必须在上线前修复？

| 优先级 | 问题 | 说明 |
|---|---|---|
| P1 | R8-002 | validate_file 只校验扩展名，不校验 MIME 类型和文件内容 |
| P1 | R8-003 | build_object_key 直接使用客户端传入的扩展名 |
| P1 | R8-005 | Submission 软删除时级联软删除 SubmissionFile |
| P1 | R8-006 | 文件访问接口必须 join Submission 校验归属 |
| P2 | R8-004 | get_upload_credentials 必须实现真实 STS 逻辑 |

### R1–R7 影响评估

**无影响**。本轮审计只读，未修改任何代码。R1–R7 的 78 passed, 1 xfailed 测试结果保持不变。

---

## 附录：审计过程中确认的关键代码事实

1. [api/v1/__init__.py:18-19](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L18-L19)：文件路由被注释，未挂载
2. [services/cos_service.py](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py)：仅骨架，get_upload_credentials 返回 `security_token: None`
3. [services/submission_service.py:106-136](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L106-L136)：submit_task 不创建 SubmissionFile 记录
4. [models/submission.py:65-83](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py#L65-L83)：SubmissionFile 表已建，但无 user_id/store_id 字段
5. [core/config.py:27-31](file:///e:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L27-L31)：COS 配置项已定义，默认空值
6. `.env.example`：COS 凭证为空模板，无硬编码密钥
7. `admin/` 目录为空，无 Web 管理后台文件
8. 小程序端 uploadFile 是微信云开发模板代码，`showItem: false`，非业务实现
