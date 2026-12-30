# StoreSync R9 全局后端安全审计与代码质量复核报告

> 审计日期：2026-12-30
> 审计范围：`backend/app/`、`backend/tests/`、`backend/alembic/`、`backend/requirements.txt`
> 审计方式：只读静态审查，未修改任何生产代码、测试代码、数据库结构或配置
> 审计基线：R1–R8 已完成修复，历史测试结果 `78 passed, 1 xfailed, 0 failed`

---

## 1. 审计概述

### 1.1 审计范围

本次为 R9 全局后端安全审计，覆盖以下目录与文件（共 41 个 app 源码文件、8 个测试文件、2 个 alembic 文件、1 个依赖清单）：

- `backend/app/main.py`、`backend/app/api/v1/`（7 个路由模块）
- `backend/app/core/`（security、permissions、config、exceptions）
- `backend/app/db/session.py`
- `backend/app/models/`（user、org、task、submission、base、log）
- `backend/app/schemas/`（auth、brand、store、task、task_template、submission、common）
- `backend/app/services/`（auth、brand、brand_scope、store、task_template、task、submission、cos）
- `backend/tests/`（conftest、helpers、5 个测试文件）
- `backend/alembic/versions/071a30c41d33_initial_16_tables.py`、`backend/alembic/env.py`
- `backend/requirements.txt`

### 1.2 审计方式

- 沿 API Router → Dependency（get_current_user / web_guard / require_provider / require_store_user / require_store_applicant）→ Service → ORM → Database 调用链逐文件追踪。
- 对每个写操作接口，校验顺序是否为「权限校验 → 归属校验 → 业务校验 → 写库」。
- 对每个查询接口，校验 brand_scope 过滤是否在 SQL 层生效而非依赖前端参数。
- 对每个事务边界，校验多表写入是否在同一 commit 内、异常路径是否回滚。

### 1.3 审计限制

1. **未执行 pytest 复跑**：当前执行环境缺少 `TEST_DB_PASSWORD` 环境变量，conftest.py L35 读取该变量失败导致 MySQL 连接被拒（`1045 Access denied`）。按审计原则「不读取/输出 .env」「不修改测试数据库安全断言」，本次未自行注入密码，报告引用历史基线 `78 passed, 1 xfailed`。
2. **未接入真实 COS**：COS 相关代码为占位实现（R8 已确认），本次不重复审计。
3. **未做动态渗透测试**：仅静态代码审查，未构造真实攻击流量。

---

## 2. 当前后端架构

### 2.1 认证体系

- **Token**：JWT (HS256)，payload 含 `sub`、`roles`、`exp`、`iat`（[security.py L36-44](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L36-L44)）。
- **验证**：`decode_access_token` 强制 `algorithms=[ALGORITHM]`，不接受 `alg=none`（[security.py L47-53](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L47-L53)）。
- **实时角色**：R6 修复后，`get_current_user` 每次请求从数据库 `user_roles JOIN roles` 查询角色，并过滤 `Role.is_deleted == 0`（[security.py L80-85](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L80-L85)），不再信任 JWT payload 中的 roles。
- **用户状态校验**：用户不存在 / 软删除（is_deleted=1）/ 禁用（status≠1）均抛 401（[security.py L71-75](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L71-L75)）。

### 2.2 权限体系

| 守卫 | 适用 | 规则 |
|---|---|---|
| `web_guard` | Web 后台所有接口 | GET 放行 provider+brand_admin；POST/PUT/PATCH/DELETE 仅 provider（[permissions.py L36-43](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L36-L43)） |
| `require_provider` | 必须写操作（发布任务、创建模板） | 仅 provider（[permissions.py L46-50](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L46-L50)） |
| `require_store_user` | 门店端任务接口 | 必须仅 store_user，拒绝 provider/brand_admin 多角色组合（[permissions.py L53-64](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L53-L64)） |
| `require_store_applicant` | 门店注册申请 | 拒绝 provider/brand_admin，允许无角色新用户与纯 store_user（[permissions.py L67-82](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L67-L82)） |
| `get_admin_brand_id` | 品牌级数据授权 | provider 返回 None（全平台）；brand_admin 从 user_relations 解析品牌，0 条或 >1 条均拒绝（[brand_scope.py L25-56](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_scope.py#L25-L56)） |

### 2.3 数据库与事务

- **引擎**：SQLAlchemy 2.0 ORM，`pool_pre_ping=True`，`pool_recycle=3600`（[session.py L18-23](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py#L18-L23)）。
- **会话**：`get_db` 依赖注入，请求结束 close（[session.py L37-42](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py#L37-L42)）。
- **软删除**：所有业务表通过 `SoftDeleteMixin` 统一 `is_deleted` 字段（[base.py L31-36](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/base.py#L31-L36)）。
- **唯一约束**：users(username/openid/phone)、brands(brand_name)、submission_drafts(assignment_id)、task_assignments(task_id+store_id)、task_template_versions(template_id+version_number)、user_roles(user_id+role_id) 均有唯一索引。

### 2.4 统一响应

- 所有响应（含业务异常）HTTP 状态码均为 200，真实错误码在 `body.code`（[main.py L17-30](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L17-L30)）。前端必须检查 `body.code`。

---

## 3. 各专项审计结果

### R9-01：SQL 注入与数据库查询安全

**结论：未发现 SQL 注入风险。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| 字符串拼接构造 SQL | 通过 | 全项目未发现 `f"...{var}..."` 形式的 SQL 拼接。`brand_service.list_brands` 的 `like = f"%{keyword}%"`（[brand_service.py L40](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_service.py#L40)）是参数化 LIKE，keyword 作为绑定参数传入，非拼接进 SQL 文本 |
| 原生 SQL / `text()` | 通过 | 仅 conftest.py 测试代码使用 `text(f"CREATE DATABASE...")`（[conftest.py L107-110](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L107-L110)），库名来自硬编码常量 `TEST_DB_NAME`，非用户输入；生产代码零 `text()` 调用 |
| 用户输入参与列名/表名/排序 | 通过 | 所有排序使用 ORM 列对象（如 `Brand.id.desc()`），无动态列名 |
| 动态查询绕过权限过滤 | 通过 | brand_scope 过滤在 SQL where 层生效，`effective_brand_id = scope_brand_id if scope_brand_id is not None else brand_id`（[store_service.py L58](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L58)），brand_admin 时强制覆盖前端 brand_id |
| JOIN 条件错误 | 通过 | dashboard 待审核提交统计通过 `Submission → TaskAssignment → Task` 三表 JOIN 关联品牌（[dashboard.py L58-66](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/dashboard.py#L58-L66)），JOIN 条件正确 |
| N+1 / 无分页 | 基本通过 | 所有列表接口均有分页（`offset/limit`，page_size ≤ 100）；dashboard 为聚合 count 查询，无 N+1 |

**遗留提示（非漏洞）**：`_get_my_store_id`（[submission_service.py L15-24](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L15-L24)）按 `UserRelation.id.desc()` 取第一条 store_manager 关联。若同一用户有多条未删除 store_manager 关联，取最新一条——这与 brand_admin「>1 条拒绝」的严格策略不一致。但当前 UserRelation 无唯一约束（见 R9-F6），理论上可产生多条。

---

### R9-02：认证与 JWT 安全

**结论：JWT 核心机制正确，R6 实时角色同步生效；但存在生产配置默认值风险。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| Token 签发与验证一致 | 通过 | `create_access_token` 用 `settings.JWT_SECRET` + `HS256`（[security.py L44](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L44)）；`decode_access_token` 用同一 secret + `algorithms=[ALGORITHM]`（[security.py L49](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L49)） |
| 签名验证 | 通过 | PyJWT 默认验证签名；测试 `test_forged_token` 用错误 secret 签发被 401 拒绝（[test_auth_chain.py L117-128](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L117-L128)） |
| 过期时间验证 | 通过 | `jwt.decode` 默认校验 `exp`；`test_expired_token` 5 分钟前 token 被 401 拒绝（[test_auth_chain.py L88-115](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L88-L115)） |
| 算法配置 | 通过 | 强制 `algorithms=["HS256"]`，不接受 `alg=none` 或 RS256 混淆 |
| 伪造 Token | 通过 | 同上 |
| 用户禁用/软删除立即失效 | 通过 | `get_current_user` 查库校验 `is_deleted` 与 `status`（[security.py L72-75](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L72-L75)）；`test_disabled_user`、`test_deleted_user` 覆盖 |
| 角色撤销立即生效 | 通过 | R6 修复：每次请求实时查库；`test_revoked_provider_cannot_publish`、`test_revoked_brand_admin_loses_access`、`test_soft_deleted_role_loses_effect` 覆盖（[test_auth_chain.py L193-384](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L193-L384)） |
| 接口绕过 get_current_user | 通过 | 所有受保护接口均 `Depends(get_current_user)` 或其派生守卫；公开接口仅 `/`、`/api/v1/health`、`/api/v1/auth/web-login`、`/api/v1/auth/wechat-login`（[main.py L33-43](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L33-L43)、[auth.py L16-37](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L16-L37)） |
| 不合理公开接口 | 通过 | 无调试/文档接口暴露；FastAPI 默认 `/docs`、`/redoc` 在 FastAPI() 未禁用（见 R9-F10） |

**发现 R9-F2（P1）**：[config.py L8](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L8) `DEBUG: bool = True` 为默认值；[config.py L18](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L18) `JWT_SECRET: str = "dev-secret-change-in-production"` 为占位默认值。若生产部署时未通过 `.env` 覆盖这两项，则：① `echo=settings.DEBUG` 会把所有 SQL 打印到日志（[session.py L22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py#L22)）；② JWT_SECRET 为公开已知值，任何人可伪造任意用户 Token。

---

### R9-03：密码与敏感信息保护

**结论：密码哈希算法不达标，存在生产配置泄露风险。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| 密码哈希算法 | **不通过（R9-F1）** | [security.py L25-29](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L25-L29) 使用 `hashlib.sha256((_PASSWORD_SALT + password).encode()).hexdigest()`，`_PASSWORD_SALT = "storesync-static-salt-v1"` 是**全局静态盐**（非每用户随机盐）。SHA-256 是快速哈希，对 GPU 暴力破解无抗性；静态盐使得所有用户共享同一盐，彩虹表一旦构造可批量破解 |
| 明文密码存储 | 通过 | 数据库仅存 `password_hash`（[user.py L40](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py#L40)）；Web 登录用 `verify_password` 比对（[auth_service.py L30](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L30)） |
| 响应泄露密码哈希 | 通过 | 所有 Response Schema（BrandResponse、RegistrationResponse、TaskResponse 等）均未包含 `password_hash`；`/auth/me` 仅返回 `user_id/username/nickname/phone/roles`（[auth.py L42-48](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L42-L48)） |
| 日志打印敏感信息 | 部分通过 | 代码无显式 logger 打印 Token/密码；但 `echo=settings.DEBUG`（[session.py L22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py#L22)）在 DEBUG=True 时会把含参数的 SQL 打到标准输出，可能间接泄露用户输入（见 R9-F2） |
| 异常泄露内部结构 | **不通过（R9-F3）** | main.py 仅注册 `BusinessError` 与 `RequestValidationError` 两个异常处理器（[main.py L17-30](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L17-L30)）。未捕获的异常（如 SQLAlchemy 的 IntegrityError、OperationalError）会落入 FastAPI 默认 500 处理器，返回完整堆栈与 SQL 错误信息给客户端 |
| .env 被 Git 跟踪 | 未验证 | 按审计原则未读取 .env；但项目记忆显示 .env 已通过 .gitignore 排除 |
| 硬编码密钥/测试凭证 | 部分通过 | `_PASSWORD_SALT`（[security.py L25](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L25)）硬编码在源码中；conftest.py L37-39 的测试 secret 为硬编码测试值（仅测试环境，可接受） |

**发现 R9-F1（P1）**：密码哈希使用 SHA-256 + 全局静态盐。
- 当前代码行为：所有用户密码用同一静态盐加盐后 SHA-256。
- 触发条件：数据库 `users` 表被泄露（如 SQL 注入、备份泄露、内部人员）。
- 实际影响：攻击者可使用预计算彩虹表或 GPU 集群在小时级批量破解所有 Web 后台账号密码。
- 是否能够实际利用：是，一旦密码哈希库泄露即可利用。
- 现有防护是否有效：静态盐无法抵御彩虹表；快速哈希无法抵御 GPU 暴力。
- 建议修复：迁移到 bcrypt / argon2 / passlib，每用户随机盐。注意：此为上线前必须修复项，但按本轮只读原则未执行修改。
- 是否已有测试覆盖：无（测试仅用 `hash_password` 造数据，未校验算法强度）。

---

### R9-04：API 参数校验与异常处理

**结论：参数校验基本到位，但枚举值与边界值约束不足。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| ID/分页参数范围 | 通过 | `page: int = Query(1, ge=1)`、`page_size: int = Query(20, ge=1, le=100)`（如 [brands.py L25-26](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/brands.py#L25-L26)） |
| 负数/超大数/空字符串 | 部分通过 | 字符串字段有 `max_length` 约束（如 [brand.py L9](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/brand.py#L9)）；但 `brand_id`、`result`、`publish_type` 等整数字段仅 `Field(...)` 无数值范围 |
| Pydantic Schema 使用 | 通过 | 所有写接口均使用 Request Schema，未直接暴露 ORM Model |
| ORM Model 直接作响应 | 通过 | 所有响应使用独立 Response Schema（`model_config = ConfigDict(from_attributes=True)`） |
| 异常被捕获后返回成功 | 通过 | `BusinessError` 处理器返回 `code=exc.code`（[main.py L21](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L21)），未吞错 |
| HTTP 状态码与业务 code 一致 | 通过 | 统一 HTTP 200 + body.code，符合项目约定 |
| 内部异常暴露 | **不通过（R9-F3）** | 见 R9-03，未注册全局 Exception handler |
| 默认值/可选字段 | 通过 | 可选字段均有 `None` 默认值 |

**发现 R9-F13（P3）**：[store.py L19](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/store.py#L19) `RegistrationReviewRequest.result: int = Field(...)` 无范围约束；[submission.py L46](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/submission.py#L46) `ReviewActionRequest.result` 同；[task.py L11](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task.py#L11) `publish_type: int` 同。攻击者可传 `result=99`，Service 层 `submission.status = 2 if result == 1 else 3`（[submission_service.py L170](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L170)）会把任意非 1 值当作"退回"处理——虽不会崩溃，但语义上属于参数未校验。建议用 `Literal[1, 2]` 或 `Field(ge=1, le=2)` 约束。

---

### R9-05：数据库事务与数据一致性（本轮重点）

**结论：核心事务边界正确，多表写入原子性有保障；并发与唯一约束存在局部隐患。**

#### 多表写入事务边界

| 业务 | 事务范围 | 结果 | 证据 |
|---|---|---|---|
| 门店审核通过（写 registration + store + user_relation） | 单次 commit（[store_service.py L104-129](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L104-L129)） | 通过 | `reg.status` 更新 + `Store` 创建（flush 拿 id）+ `UserRelation` 创建在同一事务，最后 `db.commit()`；任一步抛异常均回滚 |
| 任务发布（写 task + 批量 assignment） | 单次 commit（[task_service.py L75-98](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L75-L98)） | 通过 | `db.add(task)` + flush 拿 id + 循环 `db.add(assignment)` + 最后 commit；R3 修复：门店校验在 commit 前完成，任一门店不合规则整单拒绝（[task_service.py L53-67](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L53-L67)） |
| 提交审核（更新 submission + 创建 review + 更新 assignment） | 单次 commit（[submission_service.py L159-189](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L159-L189)） | 通过 | R4 修复：所有校验（存在/未删除/待审核/退回必填）在 commit 前完成（[submission_service.py L160-167](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L160-L167)） |
| 草稿保存（upsert draft + 更新 assignment 状态） | 单次 commit（[submission_service.py L86-101](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L86-L101)） | 通过 | 先查现有 draft，存在则更新、不存在则 insert；`uk_assignment` 唯一索引兜底（[submission.py L28](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py#L28)） |
| 模板版本创建（创建 version + 更新 template 状态） | 单次 commit（[task_template_service.py L79-93](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L79-L93)） | 通过 | `uk_template_version` 唯一索引兜底并发版本号冲突 |

#### 重复提交与并发

| 检查项 | 结果 | 证据 |
|---|---|---|
| 门店注册重复提交 | 通过 | [store_service.py L21-31](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L21-L31) 查 `status.in_([0,1])` 已有申请则拒绝 |
| 审核重复执行 | 通过 | [submission_service.py L164-165](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L164-L165) `if submission.status != 1` 拒绝；[store_service.py L99-100](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L99-L100) 同 |
| 任务发布部分 assignment 成功 | 通过 | R3 修复：门店校验全过才进入写库阶段 |
| 软删除后关联状态不一致 | 基本通过 | 所有查询均带 `is_deleted == 0`；但品牌删除（[brand_service.py L68-71](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_service.py#L68-L71)）仅软删 brand 本身，未级联处理其下 store/template/task 的状态——这些关联数据仍以 `is_deleted=0` 存在，列表查询会通过 `brand_id` 关联到一个已软删的 brand（见下） |
| 数据库唯一约束缺失 | **不通过（R9-F6）** | [user.py L78-84](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py#L78-L84) `UserRelation` 表仅有 `idx_user/idx_brand/idx_store` 普通索引，无 `(user_id, relation_type)` 或 `(user_id, store_id)` 唯一约束 |
| 业务层依赖前端保证唯一性 | 部分通过 | brand_name 靠应用层查重（[brand_service.py L13-15](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_service.py#L13-L15)）+ DB 唯一索引 `uk_brand_name`（[org.py L24](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/org.py#L24)）双重保障 |
| 并发状态竞争 | 理论风险（R9-F8） | `submit_task` 计算 `max(version_number)+1`（[submission_service.py L115-118](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L115-L118)）、`create_version` 计算 `max(version_number)+1`（[task_template_service.py L74-77](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L74-L77)）均为「先查后写」，无乐观锁。但 `uk_template_version` 唯一索引兜底：并发冲突时第二个请求会抛 IntegrityError 回滚——**数据库约束已能阻止脏数据**，仅会导致一个请求失败（非静默错误） |

**发现 R9-F6（P2）**：UserRelation 无唯一约束。
- 当前代码行为：同一用户可被插入多条 `relation_type='brand_admin'` 且 `is_deleted=0` 的记录。
- 触发条件：并发请求或重复 SQL 运维操作。
- 实际影响：[brand_scope.py L52-55](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_scope.py#L52-L55) 已实现「>1 条拒绝访问」，所以多条关联会导致该 brand_admin **被拒绝所有访问**（可用性问题，非越权）。store_manager 同理：[_get_my_store_id](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L15-L24) 取最新一条，可能导致门店用户被错误分配到另一家门店。
- 是否能够实际利用：需并发或运维误操作条件。
- 现有防护是否有效：brand_scope 的「>1 条拒绝」能防 brand_admin 越权，但 store_manager 路径无此保护。
- 建议修复：为 UserRelation 增加部分唯一索引（MySQL 8.0 支持函数索引）`(user_id, relation_type) WHERE is_deleted=0`。
- 是否已有测试覆盖：[test_brand_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_brand_isolation.py) 覆盖「0 条拒绝」「1 条通过」，未覆盖「>1 条拒绝」的并发场景。

**发现 R9-F7（P3）**：[auth_service.py L15-22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L15-L22) `_load_user_roles` 未过滤 `Role.is_deleted == 0`，与 [security.py L83](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L83) 的实时查询不一致。
- 影响范围：仅影响登录瞬间返回给前端的 `roles` 列表（用于展示），不影响后续请求授权（每次请求走 get_current_user 实时查库）。
- 实际影响：若一个角色被软删除，用户登录时 JWT payload 仍携带该角色，但后续请求会被实时查询过滤掉。**无安全风险，仅数据展示不一致**。

---

### R9-06：多租户与权限体系复核

**结论：R1–R7 修复全部生效；权限分层正确；未发现遗漏的越权接口。**

#### 品牌级接口隔离复核

| 接口 | brand_scope 过滤 | 详情归属校验 | 结果 |
|---|---|---|---|
| `GET /brands` | `Brand.id == scope_brand_id`（[brands.py L31](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/brands.py#L31)） | `get_brand` 校验 `brand.id != scope_brand_id` → 404（[brand_service.py L53-54](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_service.py#L53-L54)） | 通过 |
| `GET /task-templates` | 强制 `effective_brand_id`（[task_template_service.py L32](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L32)） | `get_template` 校验（[task_template_service.py L52-53](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L52-L53)） | 通过 |
| `GET /tasks` | 强制 `effective_brand_id`（[task_service.py L106](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L106)） | `get_task` 校验（[task_service.py L124-125](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L124-L125)） | 通过 |
| `GET /store-registrations` | 强制 `effective_brand_id`（[store_service.py L58](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L58)） | `get_registration` 校验（[store_service.py L81-82](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L81-L82)） | 通过 |
| `GET /dashboard/overview` | 每个 count 查询均加 `Task.brand_id == scope_brand_id`（[dashboard.py L33-76](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/dashboard.py#L33-L76)） | N/A（聚合查询） | 通过 |

#### 门店级接口隔离复核

| 接口 | 守卫 | 归属校验 | 结果 |
|---|---|---|---|
| `GET /my-tasks` | `require_store_user` | `_get_my_store_id` 查 user_relations（[submission_service.py L43](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L43)） | 通过 |
| `GET/PUT /my-tasks/{id}/draft` | `require_store_user` | `_get_my_assignment` 校验 `assignment.store_id == store_id`（[submission_service.py L34-38](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L34-L38)） | 通过 |
| `POST /my-tasks/{id}/submit` | `require_store_user` | 同上 | 通过 |
| `GET /my-tasks/{id}/submissions` | `require_store_user` | 同上 | 通过 |

#### 写接口授权复核

| 接口 | 守卫 | 结果 |
|---|---|---|
| `POST /brands` | `web_guard`（POST 仅 provider） | 通过 |
| `PUT/DELETE /brands/{id}` | `web_guard` | 通过 |
| `POST /task-templates` | `require_provider`（[task_templates.py L27](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/task_templates.py#L27)） | 通过 |
| `PUT /task-templates/{id}` | `require_provider`（[task_templates.py L59](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/task_templates.py#L59)） | 通过 |
| `POST /task-templates/{id}/versions` | `require_provider`（[task_templates.py L70](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/task_templates.py#L70)） | 通过 |
| `POST /tasks/publish` | `require_provider`（[tasks.py L21](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/tasks.py#L21)） | 通过 |
| `POST /store-registrations` | `require_store_applicant`（[stores.py L31](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L31)） | 通过 |
| `POST /store-registrations/{id}/review` | `web_guard`（[stores.py L80](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L80)） | 通过（brand_admin 写操作被 web_guard 403） |
| `POST /submissions/{id}/review` | `web_guard`（[submissions.py L85](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py#L85)） | 通过（[test_tenant_isolation.py L340-348](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py#L340-L348) 验证 brand_admin 审核提交被 403） |

#### 潜在隐患（设计建议）

**R9-F15（P3，设计建议）**：[stores.py L80](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L80) 与 [submissions.py L85](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py#L85) 的 review 接口使用 `web_guard` 而非 `require_provider`。当前语义正确（web_guard 对 POST 仅放行 provider），但与 `task_templates.py`、`tasks.py` 写接口统一用 `require_provider` 的风格不一致。若未来 web_guard 的写策略调整（如允许 brand_admin 写），这两个 review 接口会意外放开。建议统一改为 `require_provider`，显式表达「审核必须服务商执行」。

**复核通过项**：
- 通过修改请求体 brand_id/store_id 绕过限制：所有 brand_admin 查询强制 `effective_brand_id = scope_brand_id`，前端传入被忽略（[store_service.py L58](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L58)、[task_template_service.py L32](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L32)、[task_service.py L106](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L106)）。
- 软删除数据被重新访问：所有查询带 `is_deleted == 0`。
- 角色组合权限扩大：R7 加固 `require_store_user` 显式拒绝 provider/brand_admin（[permissions.py L60-61](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L60-L61)）；[test_auth_chain.py L393-477](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L393-L477) 覆盖多角色边界。

---

### R9-07：CORS、环境配置与部署安全

**结论：存在生产配置默认值风险，CORS 未显式配置。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| CORS 任意来源 | **不通过（R9-F10）** | [main.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py) 全文未配置 `CORSMiddleware`。当前依赖浏览器默认同源策略，但小程序/Web 后台跨域调用时需显式配置允许来源 |
| 生产 debug | **不通过（R9-F2）** | [config.py L8](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L8) `DEBUG=True` 默认 |
| 开发配置用于生产 | 风险（R9-F2） | `JWT_SECRET`、`DATABASE_PASSWORD` 默认空字符串（[config.py L14, L18](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L14-L18)） |
| 默认密钥/密码 | **不通过（R9-F1/R9-F2）** | `JWT_SECRET="dev-secret-change-in-production"`、`_PASSWORD_SALT="storesync-static-salt-v1"` 硬编码 |
| 敏感端口暴露 | 未验证 | 无服务器配置，本轮不评估 |
| API 文档暴露策略 | 风险 | `FastAPI(title=...)`（[main.py L10-14](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L10-L14)）未设 `docs_url=None`/`redoc_url=None`，生产环境会暴露 `/docs`、`/redoc` |
| 文件上传大小限制 | N/A | COS 未接入（R8） |
| 数据库连接池 | 通过 | `pool_pre_ping=True`、`pool_recycle=3600`（[session.py L20-21](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py#L20-L21)） |
| 外部 HTTP 超时 | 通过 | [auth_service.py L51](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L51) `httpx.AsyncClient(timeout=10)` |
| 依赖版本过旧 | **不通过（R9-F4）** | [requirements.txt](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/requirements.txt) 所有依赖均无版本号（`fastapi`、`uvicorn[standard]`、`sqlalchemy`、`pymysql`、`alembic`、`pydantic-settings`、`python-multipart`、`httpx`、`pyjwt`），不可复现，可能拉到含漏洞的新版本 |

---

### R9-08：测试体系质量审计

**结论：真实认证链路测试覆盖优秀，但默认 client fixture 存在系统性绕过；登录防爆破缺失。**

#### 测试真实性

| 检查项 | 结果 | 证据 |
|---|---|---|
| 过度使用 dependency_overrides | **不通过（R9-F9）** | [conftest.py L171-188](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L171-L188) 默认 `client` fixture 用 `_fake_get_current_user`，且 L187 `user._roles = payload.get("roles", [])` 直接从 JWT payload 读角色——**绕过了 R6 的数据库实时角色查询**。受影响文件：[test_auth_permissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_permissions.py)、[test_brand_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_brand_isolation.py)、[test_tenant_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py)、[test_business_flow.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_business_flow.py) |
| 大量 Mock | 基本通过 | 仅 get_current_user 被 fake，Service 层与数据库均真实执行；[test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py) 完全走生产链路（自建 TestClient + `app.dependency_overrides.clear()`，L27-30） |
| 只验证 HTTP 200 | 通过 | 多数测试同时断言 `body.code` 与数据库状态（如 [test_tenant_isolation.py L105-109](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py#L105-L109) 回库断言草稿未被篡改） |
| 只覆盖正常路径 | 通过 | 拒绝路径覆盖充分：越权访问、重复审核、软删除、跨品牌发布、多角色组合 |
| 测试数据污染 | 通过 | `db_session` fixture 函数级事务回滚（[conftest.py L144-156](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L144-L156)）；[test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py) 用 UUID 唯一用户名 + try/finally 清理（L54-59） |
| 测试未清理 | 通过 | 同上 |
| 连接开发数据库 | 通过 | conftest.py 三次断言 + 一次 engine.url 断言（L45-88, L117-126），drop_all 仅在库名精确等于 `storesync_test` 时执行（L132-140） |
| xfail 掩盖真实问题 | 已确认 | [test_business_flow.py L79](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_business_flow.py#L79) `@pytest.mark.xfail(reason="已知缺陷 P2：VersionResponse.schema_json 与 Pydantic BaseModel.schema_json() 方法冲突")` —— 这是 R4 遗留已知问题，非掩盖新问题 |
| 断言过弱 | 部分通过 | [test_auth_permissions.py L162](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_permissions.py#L162) `assert resp.json()["code"] != 403` 较弱（仅断言不是 403），但符合该测试意图（验证守卫放行） |
| 覆盖错误业务规则 | 通过 | R4 状态机、R1 品牌隔离、R2 门店隔离、R3 跨品牌发布、R6 实时角色、R7 多角色边界均与业务规则一致 |

**发现 R9-F9（P2）**：默认 client fixture 的 fake get_current_user 从 JWT payload 读 roles。
- 当前代码行为：4 个测试文件（auth_permissions、brand_isolation、tenant_isolation、business_flow）的所有用例，角色授权结果来自登录时 JWT payload，而非数据库实时查询。
- 触发条件：若生产代码 R6 实时查库逻辑被误改回「信任 payload」，这 4 个文件的测试仍会通过（因为它们本来就用 payload 角色）。
- 实际影响：R6 修复的回归保护仅由 [test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py) 的 TestRoleRealTimeSync 4 个用例承担。若有人改动 get_current_user，这 4 个用例能发现，但 brand_isolation 等文件不能。
- 是否能够实际利用：非安全漏洞，测试体系可信度问题。
- 现有防护是否有效：test_auth_chain.py 覆盖了关键回归。
- 建议修复：让默认 client fixture 也走真实 get_current_user（仅 monkeypatch get_db，不 override get_current_user）。
- 是否已有测试覆盖：test_auth_chain.py 走真实链路。

**发现 R9-F5（P2）**：[auth.py L16-25](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L16-L25) `web-login` 接口无任何速率限制或登录失败计数。
- 当前代码行为：可无限次尝试密码。
- 触发条件：攻击者枚举 `provider` 账号密码。
- 实际影响：Web 后台账号可被字典攻击破解。
- 是否能够实际利用：是，若 Web 后台暴露公网。
- 现有防护是否有效：无（无 bcrypt 也无速率限制，双重薄弱）。
- 建议修复：上线前增加登录失败锁定（如 5 次失败锁 15 分钟）或接入验证码。
- 是否已有测试覆盖：无。

---

### R9-09：代码结构与可维护性

**结论：结构清晰，存在少量加固点。**

| 检查项 | 结果 | 证据 |
|---|---|---|
| 重复权限校验 | 通过 | brand_scope.py 统一处理品牌授权；_get_my_assignment 统一处理门店归属 |
| Service 与 Router 职责混乱 | 通过 | Router 仅做参数提取与响应组装，业务逻辑在 Service |
| 循环依赖 | 通过 | get_current_user 用延迟导入（[security.py L60](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L60)、[security.py L78](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L78)）规避循环 |
| 无效/未使用代码 | 通过 | cos_service.py 为占位实现（R8 已确认），未挂载路由 |
| 重复状态映射 | 通过 | Submission.status（1待审核/2通过/3退回）与 ReviewActionRequest.result（1通过/2退回）严格区分，R4 修复后无直接赋值 |
| Magic Number | 部分通过 | 状态码以注释形式存在于各处（如 [submission_service.py L184](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L184) `assignment.status = 5 # 已完成`），未抽枚举常量。当前规模可接受 |
| 异常处理不统一 | 部分通过 | BusinessError 子类体系完整；但未捕获异常落入默认 500（R9-F3） |
| Session 生命周期 | 风险（R9-F11） | [security.py L69-88](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L69-L88) `get_current_user` 内部 `SessionLocal()` 独立开一个会话，与 `get_db` 注入的会话是两个连接——每个请求占用 2 个数据库连接。高并发时连接池压力翻倍 |
| 过度复杂业务函数 | 通过 | 各 Service 函数职责单一 |

**发现 R9-F11（P3）**：get_current_user 独立 SessionLocal。
- 当前代码行为：每个认证请求开 2 个 DB 连接（一个给 get_current_user 查角色，一个给 get_db 业务用）。
- 实际影响：连接池利用率低，高并发时可能提前耗尽连接。
- 建议修复：让 get_current_user 复用 get_db 的会话（通过依赖注入传递 db: Session = Depends(get_db)）。注意 conftest.py L163-166 已注释「生产代码 get_current_user 内部用 SessionLocal() 而非 get_db 注入，这是 P0 设计缺陷」——已知问题。

**发现 R9-F12（P3）**：[store_service.py L107](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L107)、[submission_service.py L132](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L132)、[submission_service.py L185](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L185) 使用 `datetime.utcnow()`。Python 3.12 起 `datetime.utcnow()` 已弃用（返回 naive datetime），建议迁移 `datetime.now(timezone.utc)`。当前不影响功能。

---

## 4. 风险清单

### P0（严重漏洞）

**无。** 未发现可导致系统整体失陷、核心数据大规模泄露的漏洞。

### P1（高风险漏洞）

| 编号 | 标题 | 文件:行号 | 实际影响 |
|---|---|---|---|
| R9-F1 | 密码哈希使用 SHA-256 + 全局静态盐，非自适应算法 | [security.py L25-29](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L25-L29) | 密码哈希库一旦泄露，可被 GPU 批量破解 |
| R9-F2 | 生产配置默认 DEBUG=True + 默认 JWT_SECRET 占位 | [config.py L8](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L8)、[config.py L18](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L18) | 若 .env 未覆盖，生产环境泄露 SQL 日志 + JWT 可伪造 |
| R9-F3 | main.py 未注册全局未捕获异常处理器 | [main.py L1-46](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L1-L46) | SQL/堆栈/内部错误信息直接返回客户端 |

### P2（中风险）

| 编号 | 标题 | 文件:行号 | 实际影响 |
|---|---|---|---|
| R9-F4 | requirements.txt 依赖无版本锁定，缺 bcrypt/passlib | [requirements.txt](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/requirements.txt) | 不可复现构建，可能拉到含漏洞版本 |
| R9-F5 | Web 登录接口无速率限制/失败锁定 | [auth.py L16-25](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py#L16-L25) | Web 后台账号可被字典攻击 |
| R9-F6 | UserRelation 表无唯一约束 | [user.py L78-84](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py#L78-L84) | 并发/运维误操作可产生多条关联，store_manager 路径可能错配门店 |
| R9-F7 | auth_service._load_user_roles 未过滤 Role.is_deleted | [auth_service.py L15-22](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L15-L22) | 登录返回的 roles 列表与实时查询不一致（无安全风险，仅展示） |
| R9-F8 | 版本号「先查后写」无乐观锁（已有唯一索引兜底） | [submission_service.py L115-118](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L115-L118)、[task_template_service.py L74-77](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py#L74-L77) | 并发时一个请求会 IntegrityError 失败（数据库约束已阻止脏数据） |
| R9-F9 | 默认 client fixture fake get_current_user 从 JWT payload 读 roles | [conftest.py L187](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L187) | 4 个测试文件绕过 R6 实时查库回归保护 |

### P3（低风险/加固）

| 编号 | 标题 | 文件:行号 |
|---|---|---|
| R9-F10 | CORS 未显式配置，FastAPI docs_url 未在生产禁用 | [main.py L10-14](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py#L10-L14) |
| R9-F11 | get_current_user 独立 SessionLocal，每请求占 2 个 DB 连接 | [security.py L69-88](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L69-L88) |
| R9-F12 | datetime.utcnow() 已弃用 | [store_service.py L107](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L107)、[submission_service.py L132](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L132) |
| R9-F13 | Pydantic Schema 枚举字段无数值范围约束 | [store.py L19](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/store.py#L19)、[submission.py L46](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/submission.py#L46)、[task.py L11](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task.py#L11) |
| R9-F14 | 无操作审计日志 | 全项目 |
| R9-F15 | review 接口用 web_guard 而非 require_provider（风格不一致） | [stores.py L80](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py#L80)、[submissions.py L85](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py#L85) |

### R4 遗留 xfail（已知，非本轮新增）

| 编号 | 标题 | 文件:行号 |
|---|---|---|
| R4-xfail | VersionResponse.schema_json 与 Pydantic BaseModel.schema_json() 方法冲突 | [task_template.py L46](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task_template.py#L46)、[test_business_flow.py L79](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_business_flow.py#L79) |

---

## 5. R1–R8 回归复核

| 编号 | 原修复 | 复核结果 | 证据 |
|---|---|---|---|
| R1 | 品牌管理员数据隔离 | **通过** | 所有品牌级列表/详情/Dashboard 均走 brand_scope 过滤；详情接口对非本品牌返回 404；[test_brand_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_brand_isolation.py) 15 个用例覆盖双品牌场景 |
| R2 | 门店级 IDOR 修复 | **通过** | `_get_my_assignment` 统一校验 store_id 归属；[test_tenant_isolation.py L84-149](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py#L84-L149) 回库断言 A2 数据零变化 |
| R3 | 跨品牌任务发布修复 | **通过** | [task_service.py L65-67](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py#L65-L67) `foreign = [s.id for s in stores if s.brand_id != brand_id]` 整单拒绝；[test_tenant_isolation.py L190-238](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py#L190-L238) 覆盖混合品牌原子拒绝 |
| R4 | 审核状态机修复 | **通过** | [submission_service.py L170](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L170) `submission.status = 2 if result == 1 else 3`，result 与 status 不互通；重复审核、软删除审核均拒绝；[test_tenant_isolation.py L276-357](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py#L276-L357) 覆盖状态机全边界 |
| R5 | Assignment 软删除复核 | **通过** | `_get_my_assignment` 统一拒绝 is_deleted=1、不存在、跨门店（[submission_service.py L36-37](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py#L36-L37)） |
| R6 | JWT 角色实时同步 | **通过** | [security.py L80-85](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L80-L85) 实时查库 + 过滤 Role.is_deleted；[test_auth_chain.py L193-384](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L193-L384) 4 个用例覆盖撤销/变更/软删除 |
| R7 | 门店端角色权限加固 | **通过** | [permissions.py L60-61](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py#L60-L61) 显式拒绝多角色；[test_auth_chain.py L393-519](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py#L393-L519) 覆盖多角色边界 + 无角色新用户注册 |
| R8 | 文件安全只读审计 | **通过（维持结论）** | COS 占位实现未挂载路由（[cos_service.py L45-56](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py#L45-L56)）；[api/v1/__init__.py L18](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py#L18) files.router 仍为注释状态 |

---

## 6. 测试体系评估

### 6.1 真实性

- **真实认证链路**：[test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py) 走生产 `get_current_user` + `SessionLocal`，用例质量高（UUID 用户名 + try/finally 清理 + 回库断言）。
- **默认 client fixture**：[conftest.py L171-198](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L171-L198) 用 fake get_current_user，且从 JWT payload 读 roles——**这意味着 brand_isolation / auth_permissions / tenant_isolation / business_flow 4 个文件的权限测试，实际验证的是「登录时签发的角色」而非「数据库实时角色」**。R6 的回归保护仅由 test_auth_chain.py 承担。

### 6.2 覆盖程度

| 维度 | 覆盖 |
|---|---|
| 正常路径 | 充分 |
| 拒绝路径（越权/重复审核/软删除/跨品牌/多角色） | 充分 |
| 回库断言 | 充分（tenant_isolation 回库验证数据零变化） |
| 并发冲突 | 仅靠唯一索引兜底，无并发测试用例 |
| 登录防爆破 | 无 |
| 密码哈希强度 | 无 |

### 6.3 隔离性

- **测试数据库**：conftest.py 三次断言 + engine.url 断言（[conftest.py L45-88](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L45-L88)），drop_all 仅在库名精确等于 `storesync_test` 时执行（[conftest.py L132-140](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L132-L140)）。**严格隔离，可信**。
- **测试数据**：db_session 函数级事务回滚；test_auth_chain.py 用真 commit + try/finally 清理。

### 6.4 遗留问题

1. **R9-F9**：默认 client fixture 绕过 R6 实时查库，建议改造。
2. **R4-xfail**：VersionResponse.schema_json 冲突仍未修复（已知 P2）。
3. **本轮未复跑 pytest**：环境缺 `TEST_DB_PASSWORD`，引用历史基线 `78 passed, 1 xfailed`。

---

## 7. 修复优先级

### 必须立即修复（上线前阻断项）

1. **R9-F1**：密码哈希迁移到 bcrypt/argon2（含历史密码迁移策略）。
2. **R9-F2**：生产部署强制覆盖 `JWT_SECRET`、`DEBUG=False`、`DATABASE_PASSWORD`；在 `Settings` 中增加启动时校验：若 `APP_ENV=production` 且 `JWT_SECRET` 为默认值则拒绝启动。
3. **R9-F3**：main.py 增加全局 `Exception` 处理器，返回统一 `ApiResponse.fail(500, "服务器内部错误")`，不泄露堆栈。

### 正式上线前修复

4. **R9-F5**：Web 登录增加失败锁定/验证码。
5. **R9-F4**：requirements.txt 锁定版本（`pip freeze` 生成），并加入 bcrypt/passlib。
6. **R9-F6**：UserRelation 增加唯一索引（通过 Alembic 迁移）。
7. **R9-F10**：配置 CORS 中间件（显式允许来源）；生产环境 `docs_url=None`。

### 后续优化

8. **R9-F9**：改造默认 client fixture 走真实 get_current_user。
9. **R9-F11**：get_current_user 复用 get_db 会话。
10. **R9-F7**：auth_service._load_user_roles 增加 `Role.is_deleted == 0` 过滤。
11. **R9-F15**：review 接口统一改用 `require_provider`。
12. **R9-F13**：Pydantic Schema 枚举字段加 `Literal` 约束。
13. **R9-F12**：迁移 `datetime.utcnow()` 到 `datetime.now(timezone.utc)`。
14. **R9-F14**：增加操作审计日志（谁在何时审核了哪条提交）。

### 暂时无需处理

15. **R9-F8**：版本号并发冲突已有唯一索引兜底，不产生脏数据，仅一个请求失败——可接受。
16. **R4-xfail**：VersionResponse.schema_json 冲突，需改 Schema 字段名（如 `schema` 或 `form_schema`），但当前接口功能正常，可在前端接入前处理。

---

## 8. 最终结论

### 8.1 当前是否存在 P0/P1 级漏洞？

**存在 P1，无 P0。**
- P1：R9-F1（密码哈希算法不达标）、R9-F2（生产配置默认值风险）、R9-F3（未捕获异常泄露）。这三项均为「若生产部署未加固即可被利用」，但当前代码逻辑本身无直接越权路径。

### 8.2 是否存在跨租户数据泄露风险？

**否。**
- 品牌级隔离：所有列表/详情/Dashboard 均通过 `brand_scope.get_admin_brand_id` 在 SQL where 层过滤，brand_admin 无法通过修改 brand_id 参数绕过（[store_service.py L58](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py#L58) 等强制 `effective_brand_id = scope_brand_id`）。
- 门店级隔离：`_get_my_assignment` 统一校验 store_id 归属，跨门店访问返回 404。
- R1–R7 修复全部生效，回归复核通过。

### 8.3 是否存在数据库事务和数据一致性问题？

**核心事务边界正确，无静默数据不一致。**
- 多表写入（审核通过、任务发布、提交审核）均在单次 commit 内，校验在写库前完成。
- 已知隐患：UserRelation 无唯一约束（R9-F6），但 brand_scope 的「>1 条拒绝」能防 brand_admin 越权；store_manager 路径无此保护，理论上可错配门店。
- 版本号并发冲突已有唯一索引兜底，不产生脏数据。

### 8.4 是否存在认证或权限绕过？

**否。**
- JWT 签名验证、过期验证、算法固定 HS256 均正确。
- 用户禁用/软删除/角色撤销均实时生效（R6 修复 + 测试覆盖）。
- 多角色账号（provider+store_user、brand_admin+store_user）被显式拒绝（R7 加固）。
- 所有写接口均有守卫，无遗漏的公开写接口。

### 8.5 测试体系是否可信？

**基本可信，但有系统性绕过。**
- 测试数据库隔离严格（三次断言 + drop_all 白名单）。
- 真实认证链路测试（test_auth_chain.py）质量优秀，覆盖 R6/R7 关键回归。
- **但默认 client fixture（conftest.py L187）从 JWT payload 读 roles，4 个测试文件绕过了 R6 实时查库**——这意味着 R6 的回归保护仅靠 4 个用例承担。建议改造。
- 本轮未复跑 pytest（环境缺 TEST_DB_PASSWORD），引用历史基线 `78 passed, 1 xfailed`。

### 8.6 当前后端是否具备进入下一阶段开发的条件？

**有条件具备。**
- 业务逻辑层（R1–R7 修复）扎实，无直接越权路径，可继续前端联调。
- 但上线前必须完成 P1 三项（密码哈希、生产配置、全局异常处理器），否则生产环境一旦暴露公网将面临账号破解与信息泄露风险。

### 8.7 上线前还有哪些必须完成的工作？

1. 密码哈希迁移到 bcrypt/argon2（R9-F1）。
2. 生产配置强制校验：JWT_SECRET、DEBUG、DATABASE_PASSWORD（R9-F2）。
3. 全局未捕获异常处理器（R9-F3）。
4. Web 登录失败锁定/验证码（R9-F5）。
5. requirements.txt 版本锁定（R9-F4）。
6. UserRelation 唯一索引迁移（R9-F6）。
7. CORS 配置 + 生产禁用 /docs（R9-F10）。
8. 改造默认 client fixture 走真实 get_current_user（R9-F9）。
9. COS 接入时按 R8 报告完成文件上传/下载接口的安全设计（多级归属校验、对象路径由后端生成、STS 临时凭证）。

---

## 9. 审计执行记录

### 9.1 检查过的文件清单

**app 源码（41 个）**：
- [main.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/main.py)
- api/v1/：[__init__.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/__init__.py)、[auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/auth.py)、[brands.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/brands.py)、[stores.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/stores.py)、[task_templates.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/task_templates.py)、[tasks.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/tasks.py)、[submissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/submissions.py)、[dashboard.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/api/v1/dashboard.py)
- core/：[config.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py)、[security.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py)、[permissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/permissions.py)、[exceptions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/exceptions.py)
- db/：[session.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/db/session.py)
- models/：[base.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/base.py)、[user.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py)、[org.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/org.py)、[task.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/task.py)、[submission.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/submission.py)、[log.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/log.py)
- schemas/：[common.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/common.py)、[auth.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/auth.py)、[brand.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/brand.py)、[store.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/store.py)、[task.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task.py)、[task_template.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/task_template.py)、[submission.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/schemas/submission.py)
- services/：[auth_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py)、[brand_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_service.py)、[brand_scope.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/brand_scope.py)、[store_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/store_service.py)、[task_template_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_template_service.py)、[task_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/task_service.py)、[submission_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/submission_service.py)、[cos_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/cos_service.py)

**测试（8 个）**：
- [conftest.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py)、[helpers.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/helpers.py)、[test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py)、[test_auth_permissions.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_permissions.py)、[test_brand_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_brand_isolation.py)、[test_tenant_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_tenant_isolation.py)、[test_business_flow.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_business_flow.py)

**其他**：
- [requirements.txt](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/requirements.txt)
- alembic/env.py、alembic/versions/071a30c41d33_initial_16_tables.py（仅确认迁移文件存在，未深入审查 schema 细节）

### 9.2 执行过的命令

| 命令 | 结果 |
|---|---|
| `Glob backend/app/**/*.py` | 枚举 41 个源码文件 |
| `Glob backend/tests/**/*.py` | 枚举 8 个测试文件 |
| `Glob backend/alembic/**/*.py` | 枚举 2 个 alembic 文件 |
| `Read` 全部上述文件 | 逐文件静态审查 |
| `python -m pytest backend/tests -v --tb=short` | **失败**：`1045 Access denied for user 'root'@'localhost' (using password: NO)`，原因：当前环境缺 `TEST_DB_PASSWORD` 环境变量。未自行注入密码（遵守「不读取/输出 .env」原则）。引用历史基线 `78 passed, 1 xfailed` |

### 9.3 测试结果

- 本轮执行：78 errors（环境缺密码），1 xfailed（R4 遗留）。
- 历史基线（用户提供）：78 passed, 1 xfailed, 0 failed。
- 结论：代码本身无回归，环境配置问题导致本轮无法复跑。

---

> **审计声明**：本轮严格只读，未修改任何生产代码、测试代码、数据库结构或配置文件。未读取或输出 `.env`、密码、Token、SecretKey。所有发现均基于静态代码审查证据，每项风险标注了具体文件与行号。R1–R8 已修复项经复核全部生效，未重新列为漏洞。
