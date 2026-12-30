# StoreSync 后端自动化测试报告

> 测试日期：2026-12-28
> 测试框架：pytest 9.2.0 + FastAPI TestClient
> 测试库：storesync_test（与开发库 storesync 隔离）
> 结果：**19 通过 / 3 xfailed（已知缺陷）/ 0 失败**

---

## 一、测试执行结果

```
tests/test_auth_permissions.py::TestAuth::test_web_login_success PASSED
tests/test_auth_permissions.py::TestAuth::test_web_login_wrong_password PASSED
tests/test_auth_permissions.py::TestAuth::test_web_login_unknown_user PASSED
tests/test_auth_permissions.py::TestAuth::test_me_requires_token PASSED
tests/test_auth_permissions.py::TestAuth::test_me_with_token PASSED
tests/test_auth_permissions.py::TestRolePermissions::test_brand_admin_can_get_brands PASSED
tests/test_auth_permissions.py::TestRolePermissions::test_brand_admin_cannot_create_brand PASSED
tests/test_auth_permissions.py::TestRolePermissions::test_provider_can_create_brand PASSED
tests/test_auth_permissions.py::TestRolePermissions::test_provider_can_publish_task PASSED
tests/test_auth_permissions.py::TestRolePermissions::test_brand_admin_cannot_publish_task PASSED

tests/test_business_flow.py::TestBrandStore::test_create_and_get_brand PASSED
tests/test_business_flow.py::TestBrandStore::test_register_and_review_store PASSED
tests/test_business_flow.py::TestBrandStore::test_reject_requires_comment PASSED
tests/test_business_flow.py::TestTaskTemplateVersion::test_published_template_cannot_be_edited PASSED
tests/test_business_flow.py::TestTaskTemplateVersion::test_create_new_version_keeps_history XFAIL
tests/test_business_flow.py::TestTaskPublish::test_publish_by_brand_generates_assignments PASSED
tests/test_business_flow.py::TestTaskPublish::test_publish_by_specified_stores PASSED
tests/test_business_flow.py::TestTaskPublish::test_cross_brand_store_is_rejected XFAIL
tests/test_business_flow.py::TestDraftSubmitReview::test_draft_save_and_recover PASSED
tests/test_business_flow.py::TestDraftSubmitReview::test_submit_creates_new_version_on_resubmit PASSED
tests/test_business_flow.py::TestDraftSubmitReview::test_review_pending_only XFAIL
tests/test_business_flow.py::TestDraftSubmitReview::test_dashboard_overview PASSED

============ 19 passed, 3 xfailed, 10 warnings in 4.96s ============
```

---

## 二、测试覆盖的功能点

### 认证与权限（10 个用例）
- ✅ Web 登录成功 / 密码错误 / 用户不存在
- ✅ 未带 token 访问受保护接口 → 401
- ✅ 带 token 获取当前用户信息
- ✅ brand_admin 可读品牌列表（GET 通）
- ✅ brand_admin 不能创建品牌（POST 被拒 403）
- ✅ provider 能创建品牌
- ✅ provider 能通过发布权限守卫
- ✅ brand_admin 不能发布任务（403）

### 品牌与门店（3 个用例）
- ✅ 创建品牌并查询详情
- ✅ 门店注册提交 → 重复提交被拒 → 审核通过 → 重复审核被拒
- ✅ 退回注册必须填原因

### 任务模板与版本（2 个用例）
- ✅ 已发布模板不能编辑（400）
- ⚠️ 创建新版本保留历史（xfail：Pydantic schema_json 字段名冲突）

### 任务发布（3 个用例）
- ✅ 按品牌发布 → 自动生成所有门店分配
- ✅ 按指定门店发布 → 只发给选中的门店
- ⚠️ 跨品牌门店发布应被拒（xfail：已知缺陷 P4）

### 草稿、提交、审核（4 个用例）
- ✅ 草稿保存并恢复
- ✅ 退回后重新提交生成新版本号（v1 → v2），历史保留
- ⚠️ 重复审核应被拒（xfail：已知缺陷 P1 运算符优先级）
- ✅ 工作台统计返回正确

---

## 三、已知代码缺陷（测试暴露，未修复）

| 编号 | 位置 | 问题 | 影响 | xfail 用例 |
|---|---|---|---|---|
| P1 | submission_service.py:140 | `submission is None or submission.is_deleted == 0 and submission.status != 1` 运算符优先级错误，应为 `is None or (is_deleted == 0 and status != 1)` | 重复审核已处理的提交不会被拒 | test_review_pending_only |
| P2 | schemas/task_template.py:38 | `VersionResponse.schema_json` 字段名与 Pydantic BaseModel.schema_json() 方法冲突 | 版本列表序列化异常 | test_create_new_version_keeps_history |
| P3 | task_service.py publish | publish_type=2 时 store_ids 不校验是否同品牌 | 可跨品牌发布任务 | test_cross_brand_store_is_rejected |
| P4 | security.py:69 | `get_current_user` 内部用 SessionLocal() 而非 get_db 注入 | 测试需 monkeypatch；生产代码设计问题 | （测试已绕过） |

> 以上缺陷均**未修改业务代码**，仅在测试中标记为 xfail。待你确认后再修。

---

## 四、测试账号说明

### 测试库账号（pytest 自动创建）
| 账号 | 密码 | 角色 | 用途 |
|---|---|---|---|
| provider_test | pass123 | provider | 服务商所有操作 |
| brand_admin_test | pass123 | brand_admin | 品牌管理员只读 |
| store_user_test | pass123 | store_user | 门店用户（openid=test_openid_1） |

### 开发库账号（seed.py 创建）
| 账号 | 密码 | 角色 | 用途 |
|---|---|---|---|
| admin | admin123 | provider | 开发环境手动测试 |

### 如何新增 brand_admin / store_user 测试账号
```python
# 在 tests/conftest.py 的 _make_user 里已支持，测试函数直接用 fixture 即可
def test_something(client, brand_admin_user):  # 自动创建 brand_admin_test
    ...
```

---

## 五、如何运行测试

```powershell
cd e:\Odyssey\1226资料收集小程序\store-sync-miniprogram\backend

# 设置测试库密码（从 .env 读）
$env_content = Get-Content ".env"
$dbPassword = ($env_content | Where-Object { $_ -match "^DATABASE_PASSWORD=" }) -replace "^DATABASE_PASSWORD=", ""
$env:TEST_DB_PASSWORD = $dbPassword

# 运行全部测试
.venv\Scripts\python.exe -m pytest tests/ -v

# 只跑认证测试
.venv\Scripts\python.exe -m pytest tests/test_auth_permissions.py -v

# 只跑业务流程
.venv\Scripts\python.exe -m pytest tests/test_business_flow.py -v
```

---

## 六、测试隔离设计

- **独立测试库**：`storesync_test`，与开发库 `storesync` 完全隔离
- **事务回滚**：每个测试函数开始时开事务，结束后回滚，不污染数据
- **自动建表**：conftest.py 在 session 开始时 `Base.metadata.create_all(engine)`，结束时 `drop_all`
- **不依赖开发库**：即使 storesync 库里有数据，测试也不会碰到

---

## 七、未覆盖的测试场景（待补充）

| 场景 | 状态 | 原因 |
|---|---|---|
| 微信 code2session 登录 | 待测试 | 需要真微信 code，无法自动化 |
| COS 文件上传 | 待测试 | 需要真实 COS 配置 |
| 门店用户只能看本门店数据 | 待测试 | 需要造第二个门店 + 用户 |
| 品牌管理员只能看本品牌数据 | 待测试 | 需要造第二个品牌 + 用户 |
| 接口边界（分页参数、超长字段） | 待测试 | 非核心路径，可后补 |
