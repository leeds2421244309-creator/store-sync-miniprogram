# StoreSync 数据库设计文档 V1.0

> 版本：V1.0（MVP 第一版）
> 日期：2026-12-28
> 依据：docs/需求分析.md §6（数据需求）、docs/产品设计/（R01-R12 规则）
> 状态：待审阅确认，确认后据此编写 SQLAlchemy Models
> 数据库：MySQL 8.0，字符集 utf8mb4 / utf8mb4_unicode_ci

---

## 一、设计原则

1. 所有表统一含 `id`（BIGINT 自增主键）、`created_at`、`updated_at`、`is_deleted`（软删除标记）。
2. 外键关系通过索引约束，不强制使用数据库级外键约束（便于迁移和大批量操作，应用层保证一致性）。
3. 动态表单配置（schema）和提交内容（content）使用 JSON 字段存储，由后端校验结构。
4. 业务数据与文件元数据分离：文件内容存腾讯云 COS，MySQL 仅存路径和元数据。
5. 不引入 Redis / 消息队列，第一版全部同步处理。
6. 品牌、门店、用户的组织关系通过独立关联表管理（保留 UserRelation），不在业务主表写死关联 ID。

---

## 二、实体关系总览

```
users ──< user_roles >── roles                  （用户-角色，多对多）
users ──< user_relations >── brands / stores    （用户-组织关系，多对多兼容未来扩展）
brands ──< stores                               （品牌-门店，一对多）
stores ──< store_registrations                  （门店注册申请，一对多）
brands ──< task_templates                       （品牌-任务模板）
task_templates ──< task_template_versions       （模板-版本）
task_template_versions ──< tasks                （版本-任务发布实例）
tasks ──< task_assignments                      （任务-门店分配）
task_assignments ──< submission_drafts           （分配-草稿）
task_assignments ──< submissions                （分配-正式提交）
submissions ──< submission_files                （提交-文件元数据）
submissions ──< reviews                        （提交-审核记录）
users ──< operation_logs                        （用户-操作日志）
```

---

## 三、表结构详细设计

### 3.1 users（用户表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| openid | VARCHAR(64) | 否 | | 微信 OpenID，唯一索引 |
| union_id | VARCHAR(64) | 是 | NULL | 微信 UnionID（预留） |
| phone | VARCHAR(20) | 是 | NULL | 手机号，唯一索引（可空，绑定后填入） |
| nickname | VARCHAR(64) | 是 | NULL | 微信昵称 |
| avatar_url | VARCHAR(512) | 是 | NULL | 头像 URL |
| name | VARCHAR(64) | 是 | NULL | 真实姓名（负责人） |
| status | TINYINT | 否 | 1 | 1=正常 2=禁用 |
| last_login_at | DATETIME | 是 | NULL | 最后登录时间 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |
| is_deleted | TINYINT | 否 | 0 | 软删除标记 |

索引：
- UNIQUE uk_openid: openid
- UNIQUE uk_phone: phone
- INDEX idx_status: status

---

### 3.2 roles（角色表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| role_code | VARCHAR(32) | 否 | | 角色编码：provider / brand_admin / store_user |
| role_name | VARCHAR(64) | 否 | | 角色名称 |
| description | VARCHAR(255) | 是 | NULL | 角色描述 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

初始数据：
| role_code | role_name |
|---|---|
| provider | 服务商 |
| brand_admin | 品牌管理员 |
| store_user | 门店用户 |

---

### 3.3 user_roles（用户角色关联表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| user_id | BIGINT UNSIGNED | 否 | | 关联 users.id |
| role_id | BIGINT UNSIGNED | 否 | | 关联 roles.id |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |

索引：
- UNIQUE uk_user_role: (user_id, role_id)
- INDEX idx_role: role_id

---

### 3.4 user_relations（用户组织关系表）

> **设计决策**：保留此表，即使 MVP 阶段 Q2/Q3 确认"不允许多关联"，也为未来扩展留空间。MVP 阶段每个用户只允许一条有效记录。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| user_id | BIGINT UNSIGNED | 否 | | 关联 users.id |
| brand_id | BIGINT UNSIGNED | 是 | NULL | 关联 brands.id（品牌管理员填入，门店用户可空或冗余） |
| store_id | BIGINT UNSIGNED | 是 | NULL | 关联 stores.id（门店用户填入） |
| relation_type | VARCHAR(32) | 否 | | 关系类型：brand_admin / store_manager |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_user: user_id
- INDEX idx_brand: brand_id
- INDEX idx_store: store_id

---

### 3.5 brands（品牌表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| brand_name | VARCHAR(128) | 否 | | 品牌名称 |
| brand_code | VARCHAR(64) | 是 | NULL | 品牌编码（预留） |
| description | VARCHAR(512) | 是 | NULL | 品牌描述 |
| logo_url | VARCHAR(512) | 是 | NULL | 品牌 Logo |
| status | TINYINT | 否 | 1 | 1=正常 2=停用 |
| contact_name | VARCHAR(64) | 是 | NULL | 品牌联系人 |
| contact_phone | VARCHAR(20) | 是 | NULL | 品牌联系电话 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- UNIQUE uk_brand_name: brand_name
- INDEX idx_status: status

---

### 3.6 stores（门店表）

> 门店注册确认通过后才写入此表。注册申请在 store_registrations 表。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| brand_id | BIGINT UNSIGNED | 否 | | 关联 brands.id |
| store_name | VARCHAR(128) | 否 | | 门店名称 |
| store_code | VARCHAR(64) | 是 | NULL | 门店编码（预留） |
| contact_name | VARCHAR(64) | 否 | | 负责人姓名 |
| phone | VARCHAR(20) | 否 | | 联系电话 |
| address | VARCHAR(255) | 是 | NULL | 门店地址 |
| business_license_url | VARCHAR(512) | 是 | NULL | 营业执照文件路径 |
| status | TINYINT | 否 | 1 | 1=正常 2=停用 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_brand: brand_id
- INDEX idx_store_name: store_name
- INDEX idx_status: status

---

### 3.7 store_registrations（门店注册申请表）

> **Q1 决策**：驳回后允许重新提交，重新提交生成新申请记录（不覆盖旧记录）。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| user_id | BIGINT UNSIGNED | 否 | | 申请人 users.id |
| brand_id | BIGINT UNSIGNED | 否 | | 申请关联品牌 brands.id |
| store_name | VARCHAR(128) | 否 | | 门店名称 |
| contact_name | VARCHAR(64) | 否 | | 负责人姓名 |
| phone | VARCHAR(20) | 否 | | 联系电话 |
| address | VARCHAR(255) | 是 | NULL | 门店地址 |
| store_info_json | JSON | 是 | NULL | 扩展信息（营业执照等附件） |
| status | TINYINT | 否 | 0 | 0=待确认 1=已通过 2=已驳回 |
| reviewer_id | BIGINT UNSIGNED | 是 | NULL | 审核人 users.id（服务商） |
| review_comment | VARCHAR(512) | 是 | NULL | 审核意见（驳回原因） |
| reviewed_at | DATETIME | 是 | NULL | 审核时间 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_user: user_id
- INDEX idx_brand: brand_id
- INDEX idx_status: status
- INDEX idx_reviewer: reviewer_id

---

### 3.8 task_templates（任务模板表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| brand_id | BIGINT UNSIGNED | 否 | | 所属品牌 brands.id |
| name | VARCHAR(128) | 否 | | 模板名称 |
| description | VARCHAR(512) | 是 | NULL | 模板描述 |
| status | TINYINT | 否 | 1 | 1=草稿（可编辑） 2=已发布（不可改） |
| created_by | BIGINT UNSIGNED | 否 | | 创建人 users.id |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_brand: brand_id
- INDEX idx_status: status
- INDEX idx_created_by: created_by

---

### 3.9 task_template_versions（任务模板版本表）

> **R07/R08 决策**：发布后不可直接修改，修改必须创建新版本；旧版本及其历史提交保留。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| template_id | BIGINT UNSIGNED | 否 | | 关联 task_templates.id |
| version_number | INT UNSIGNED | 否 | 1 | 版本号（从1递增） |
| title | VARCHAR(128) | 否 | | 本次发布任务标题 |
| description | VARCHAR(512) | 是 | NULL | 任务说明 |
| schema_json | JSON | 否 | | 动态表单字段配置（见下方结构） |
| created_by | BIGINT UNSIGNED | 否 | | 创建人 users.id |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- UNIQUE uk_template_version: (template_id, version_number)
- INDEX idx_template: template_id

**schema_json 结构示例：**
```json
{
  "fields": [
    {
      "field_key": "store_name",
      "field_label": "门店名称",
      "field_type": "text",
      "required": true,
      "placeholder": "请输入门店名称",
      "sort_order": 1,
      "options": null,
      "validation": {"max_length": 128}
    },
    {
      "field_key": "business_photo",
      "field_label": "门头照片",
      "field_type": "image",
      "required": true,
      "sort_order": 2,
      "upload_limit": {"max_count": 3, "max_size_mb": 10, "formats": ["jpg","png"]}
    }
  ]
}
```

**field_type 枚举**：text（单行文本）、textarea（多行文本）、radio（单选）、checkbox（多选）、date（日期）、phone（手机号）、image（图片上传）、video（视频上传）

---

### 3.10 tasks（任务发布实例表）

> **Q8 决策**：含截止时间字段，第一版含"已截止"状态判断（通过任务分配状态体现）。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| template_id | BIGINT UNSIGNED | 否 | | 关联 task_templates.id |
| version_id | BIGINT UNSIGNED | 否 | | 关联 task_template_versions.id（固化版本） |
| brand_id | BIGINT UNSIGNED | 否 | | 发布对象品牌 brands.id |
| title | VARCHAR(128) | 否 | | 任务标题（冗余自版本） |
| description | VARCHAR(512) | 是 | NULL | 任务说明（冗余自版本） |
| deadline | DATETIME | 是 | NULL | 截止时间 |
| publish_type | TINYINT | 否 | | 1=按品牌发布 2=按指定门店发布 |
| published_by | BIGINT UNSIGNED | 否 | | 发布人 users.id |
| published_at | DATETIME | 否 | CURRENT_TIMESTAMP | 发布时间 |
| status | TINYINT | 否 | 1 | 1=进行中 2=已结束 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_template: template_id
- INDEX idx_version: version_id
- INDEX idx_brand: brand_id
- INDEX idx_published_by: published_by
- INDEX idx_status: status

---

### 3.11 task_assignments（门店任务分配表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| task_id | BIGINT UNSIGNED | 否 | | 关联 tasks.id |
| store_id | BIGINT UNSIGNED | 否 | | 关联 stores.id |
| status | TINYINT | 否 | 1 | 1=待完成 2=草稿中 3=待审核 4=待修改 5=已完成 6=已截止 |
| assigned_at | DATETIME | 否 | CURRENT_TIMESTAMP | 分配时间 |
| submitted_at | DATETIME | 是 | NULL | 最近正式提交时间 |
| completed_at | DATETIME | 是 | NULL | 审核通过时间 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- UNIQUE uk_task_store: (task_id, store_id)
- INDEX idx_task: task_id
- INDEX idx_store: store_id
- INDEX idx_status: status

---

### 3.12 submission_drafts（表单草稿表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| assignment_id | BIGINT UNSIGNED | 否 | | 关联 task_assignments.id |
| content_json | JSON | 是 | NULL | 草稿填写内容 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- UNIQUE uk_assignment: assignment_id（一个分配只有一份草稿）

---

### 3.13 submissions（正式提交记录表）

> **Q7 决策**：审核退回后重新提交生成新的 submission 记录，保留历史快照。

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| assignment_id | BIGINT UNSIGNED | 否 | | 关联 task_assignments.id |
| version_number | INT UNSIGNED | 否 | 1 | 第几次提交（1=首次，2=退回后重提...） |
| version_id | BIGINT UNSIGNED | 否 | | 关联 task_template_versions.id（提交时的表单版本快照） |
| content_json | JSON | 否 | | 提交内容快照 |
| status | TINYINT | 否 | 1 | 1=待审核 2=审核通过 3=审核退回 |
| submitted_by | BIGINT UNSIGNED | 否 | | 提交人 users.id |
| submitted_at | DATETIME | 否 | CURRENT_TIMESTAMP | 提交时间 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_assignment: assignment_id
- INDEX idx_version: version_id
- INDEX idx_status: status
- INDEX idx_submitted_by: submitted_by

---

### 3.14 submission_files（提交文件元数据表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| submission_id | BIGINT UNSIGNED | 否 | | 关联 submissions.id |
| field_key | VARCHAR(64) | 否 | | 对应表单字段 key |
| object_key | VARCHAR(512) | 否 | | 腾讯云 COS 对象路径 |
| file_name | VARCHAR(255) | 否 | | 原始文件名 |
| file_type | VARCHAR(32) | 否 | | image / video |
| file_size | BIGINT UNSIGNED | 否 | 0 | 文件大小（字节） |
| mime_type | VARCHAR(64) | 是 | NULL | MIME 类型 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_submission: submission_id
- INDEX idx_field: field_key

---

### 3.15 reviews（审核记录表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| submission_id | BIGINT UNSIGNED | 否 | | 关联 submissions.id |
| result | TINYINT | 否 | | 1=通过 2=退回 |
| comment | VARCHAR(512) | 是 | NULL | 审核意见（退回时必填原因） |
| reviewer_id | BIGINT UNSIGNED | 否 | | 审核人 users.id |
| reviewed_at | DATETIME | 否 | CURRENT_TIMESTAMP | 审核时间 |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |
| updated_at | DATETIME | 否 | CURRENT_TIMESTAMP ON UPDATE | |
| is_deleted | TINYINT | 否 | 0 | |

索引：
- INDEX idx_submission: submission_id
- INDEX idx_reviewer: reviewer_id
- INDEX idx_result: result

---

### 3.16 operation_logs（操作日志表）

| 字段 | 类型 | 空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGINT UNSIGNED | 否 | AUTO_INCREMENT | 主键 |
| user_id | BIGINT UNSIGNED | 否 | | 操作人 users.id |
| action | VARCHAR(64) | 否 | | 操作类型，如 login / create_brand / submit_task |
| target_type | VARCHAR(64) | 是 | NULL | 操作对象类型，如 brand / store / task |
| target_id | BIGINT UNSIGNED | 是 | NULL | 操作对象 ID |
| detail | JSON | 是 | NULL | 操作详情 |
| ip_address | VARCHAR(45) | 是 | NULL | 操作 IP |
| created_at | DATETIME | 否 | CURRENT_TIMESTAMP | |

索引：
- INDEX idx_user: user_id
- INDEX idx_action: action
- INDEX idx_target: (target_type, target_id)

---

## 四、关键设计决策映射（Q1-Q9）

| 决策 | 对应表/字段 | 设计体现 |
|---|---|---|
| Q1 驳回后允许重新提交 | store_registrations.status 可从 2 回到 0；新提交生成新记录 | 不覆盖旧记录 |
| Q2 一用户一门店 | user_relations 中 store_id 有效记录唯一（应用层校验） | 保留关联表兼容未来扩展 |
| Q3 一门店一管理用户 | stores 不直接存 user_id，通过 user_relations 反查 | 同上 |
| Q4 门店改品牌需重新审核 | 修改 stores.brand_id 时，创建 store_registrations 记录 | 走审核流程 |
| Q5 品牌管理员 MVP 只读 | 不单独建表，通过 roles + user_relations 控制 | 第一阶段不开发品牌管理员功能 |
| Q6 同后台按角色显示 | roles.role_code 区分 provider / brand_admin / store_user | 前端按角色显示菜单，服务商管理员可以看门店进度并且操作，品牌管理员只能看不能操作，相当于没有给品牌管理员开操作权限，页面是一样的 |
| Q7 退回后新建提交版本 | submissions.version_number 递增，status 回到 3（待修改） | 历史提交保留 |
| Q8 含截止时间+已截止状态 | tasks.deadline + task_assignments.status=6 | 定时任务或查询时判断逾期 |
| Q9 不建 Order 表 | 无 | 订单管理不纳入 MVP |

---

## 五、状态枚举汇总

### task_assignments.status（门店任务状态）
| 值 | 含义 |
|---|---|
| 1 | 待完成 |
| 2 | 草稿中 |
| 3 | 待审核 |
| 4 | 待修改 |
| 5 | 已完成 |
| 6 | 已截止 |

### submissions.status（提交状态）
| 值 | 含义 |
|---|---|
| 1 | 待审核 |
| 2 | 审核通过 |
| 3 | 审核退回 |

### store_registrations.status（注册申请状态）
| 值 | 含义 |
|---|---|
| 0 | 待确认 |
| 1 | 已通过 |
| 2 | 已驳回 |

### users.status / brands.status / stores.status
| 值 | 含义 |
|---|---|
| 1 | 正常 |
| 2 | 禁用 / 停用 |

### tasks.status
| 值 | 含义 |
|---|---|
| 1 | 进行中 |
| 2 | 已结束 |

---

## 六、后续步骤

1. **本文件待你审阅确认** → 确认后写 SQLAlchemy Models（backend/app/models/）。
2. Models 写完后，等 DB-06（Alembic init）完成，一次性生成迁移脚本并执行。
3. 每张表的 created_at / updated_at / is_deleted 由 Base 类统一混入，不重复定义。
