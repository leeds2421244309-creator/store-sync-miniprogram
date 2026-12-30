# StoreSync R10-B：生产环境配置强制校验完成报告

> 执行日期：2026-12-30
> 对应 R9 发现：R9-F2（P1）
> 执行范围：仅 R10-B，未触碰 R10-A 密码哈希、R10-C/D/E 批次
> 测试结果：**104 passed, 1 xfailed, 0 failed**（R10-A 基线 92 passed，新增 12 个配置测试）

---

## 1. 原有配置实现

**位置**：[config.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py)（改造前）

```python
class Settings(BaseSettings):
    APP_ENV: str = "development"   # 字段已存在但从未被使用
    DEBUG: bool = True             # 默认 True
    JWT_SECRET: str = "dev-secret-change-in-production"  # 占位符硬编码为默认值
```

**问题**：
- `APP_ENV` 字段虽存在，但代码中**没有任何校验逻辑**区分开发/生产。
- 生产环境部署时若忘记设置 `APP_ENV=production` 或忘记覆盖 `JWT_SECRET`，应用会以默认不安全配置静默启动：
  - `DEBUG=True` → SQL 日志全量打印到标准输出。
  - `JWT_SECRET="dev-secret-change-in-production"` → 公开已知密钥，任何人可伪造任意用户 Token。
- 无启动时拦截机制。

---

## 2. 新配置校验机制

**实现方式**：在 [config.py L55-88](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L55-L88) 添加 `@model_validator(mode="after")`：

```python
@model_validator(mode="after")
def validate_production_config(self) -> "Settings":
    if self.APP_ENV != "production":
        return self  # 开发/测试环境宽松，不校验

    errors = []
    if self.DEBUG:
        errors.append("生产环境必须设置 DEBUG=False")
    if self.JWT_SECRET in _PLACEHOLDER_JWT_SECRETS:
        errors.append("生产环境必须提供安全的 JWT_SECRET：不得使用默认占位符或空值")
    elif len(self.JWT_SECRET) < 32:
        errors.append("生产环境 JWT_SECRET 长度不足：至少需要 32 字符")

    if errors:
        raise ValueError("；".join(errors))  # pydantic 包装为 ValidationError，阻止启动
    return self
```

**占位符黑名单**（[config.py L8-12](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py#L8-L12)）：
- `""`（空）
- `"dev-secret-change-in-production"`（开发默认值）
- `"change-me-to-a-random-long-secret"`（.env.example 占位符）

**设计要点**：
1. **开发环境（`APP_ENV=development`）**：完全宽松，所有默认值可用，不打断本地开发。
2. **生产环境（`APP_ENV=production`）**：强制校验，不合法时 pydantic 抛 `ValidationError`，应用启动失败。
3. **错误信息不含真实密钥值**：只描述问题类别（"DEBUG 必须为 False"、"长度不足"），不回显 `JWT_SECRET` 内容。
4. **多错误合并报告**：DEBUG=True + 占位符密钥同时存在时，一次性报告所有问题。

---

## 3. 修改文件清单

| 文件 | 修改类型 | 说明 |
|---|---|---|
| [app/core/config.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/config.py) | 改造 | 新增 `model_validator` 生产校验、占位符黑名单常量、最小长度常量 |
| [.env.example](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/.env.example) | 更新 | 增加 `APP_ENV`/`DEBUG` 注释、JWT_SECRET 生成命令示例、禁止使用占位符提示 |
| [tests/test_production_config.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_production_config.py) | 新增 | 12 个测试用例 |

**未修改**：
- 真实 `.env` 文件（按审计原则不读取、不输出）
- `JWT_SECRET` 类默认值（仍是 `dev-secret-change-in-production`，开发环境继续可用）
- `main.py`、`security.py`、其他业务代码
- R10-A 已完成的密码哈希逻辑

---

## 4. 新增测试用例

[tests/test_production_config.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_production_config.py) 共 12 个：

### TestProductionRejects（6 个）
- `test_prod_rejects_debug_true`：DEBUG=True → 启动失败
- `test_prod_rejects_placeholder_jwt_secret_dev_default`：用开发默认密钥 → 失败
- `test_prod_rejects_placeholder_jwt_secret_example`：用 .env.example 占位符 → 失败
- `test_prod_rejects_empty_jwt_secret`：空密钥 → 失败
- `test_prod_rejects_short_jwt_secret`：密钥 < 32 字符 → 失败
- `test_prod_rejects_debug_and_placeholder_together`：多项非法同时存在 → 错误信息包含全部问题

### TestProductionAccepts（2 个）
- `test_prod_accepts_valid_config`：DEBUG=False + 48 字符随机串 → 正常构造
- `test_prod_accepts_exactly_32_char_secret`：恰好 32 字符 → 通过边界

### TestDevelopmentRelaxed（3 个）
- `test_dev_allows_debug_true`：开发环境 DEBUG=True 正常
- `test_dev_allows_default_jwt_secret`：开发环境用默认密钥正常
- `test_dev_allows_empty_jwt_secret`：开发环境空密钥也不报错

### TestErrorMessageSafety（1 个）
- `test_error_message_does_not_leak_secret_value`：错误信息不含密钥原值

---

## 5. 测试执行结果

```
================ 104 passed, 1 xfailed, 13 warnings in 51.91s =================
```

- **R10-A 基线**：92 passed
- **本轮新增**：12 passed
- **R1-R8 + R10-A 回归**：92 passed 全部通过，无破坏
- **1 xfailed**：R4 遗留（VersionResponse.schema_json 冲突），非本轮引入

**测试策略说明**：
- 直接构造 `Settings(**kwargs)` 实例，**不依赖真实 .env**，避免读取敏感配置。
- 通过关键字参数显式传值，覆盖默认值。
- 一个测试用例曾因 `.env` 真实存在导致 pydantic-settings 从中读取 `JWT_SECRET` 覆盖类默认值——已通过显式传参修复。

---

## 6. 对现有开发环境的影响

**零影响。**

- 开发环境 `APP_ENV` 默认 `"development"`，`model_validator` 直接 `return self`，不触发任何校验。
- `JWT_SECRET` 类默认值未更换，现有开发 Token 全部继续有效。
- 真实 `.env` 文件未被修改。
- 测试运行正常（从 `.env` 提取 `DATABASE_PASSWORD` 作为 `TEST_DB_PASSWORD`，未输出其他内容）。

---

## 7. 对生产部署的影响

**部署人员必须显式提供**：

```bash
# .env 生产示例（占位，非真实值）
APP_ENV=production
DEBUG=false
JWT_SECRET=<48 字符随机串，可用 python -c "import secrets; print(secrets.token_urlsafe(48))" 生成>
```

**未提供或提供不安全值时**：应用启动时 pydantic 抛 `ValidationError`，进程退出，错误信息类似：
```
ValueError: 生产环境必须设置 DEBUG=False；生产环境必须提供安全的 JWT_SECRET：不得使用默认占位符或空值
```

---

## 8. 尚未解决的问题

1. **R10-C（全局异常处理器）未执行**：未捕获异常仍可能返回堆栈。
2. **R10-D1（登录限流）未执行**：Web 登录仍无暴力破解防护。
3. **R10-D2（UserRelation 唯一约束）未执行**：UserRelation 表仍无唯一约束。
4. **R10-E1（测试认证链路加固）未执行**：默认 client fixture 仍绕过 R6 实时查库。
5. **R10-E2（依赖版本锁定）未执行**：requirements.txt 仍无版本号。
6. **R10-E3（已删除角色过滤）未执行**：`auth_service._load_user_roles` 仍未过滤 `Role.is_deleted`。
7. **生产 .env 实际配置**：本轮未接触真实 .env，部署时需运维人员按上述模板配置。

---

## 最终验收回答

| 问题 | 答案 |
|---|---|
| 生产环境缺失 JWT_SECRET 是否启动失败？ | **是**。`test_prod_rejects_empty_jwt_secret` 覆盖 |
| 生产环境使用默认 JWT_SECRET 是否启动失败？ | **是**。`test_prod_rejects_placeholder_jwt_secret_dev_default`、`test_prod_rejects_placeholder_jwt_secret_example` 覆盖 |
| 生产环境 DEBUG=True 是否启动失败？ | **是**。`test_prod_rejects_debug_true` 覆盖 |
| 生产环境合法配置能否启动？ | **能**。`test_prod_accepts_valid_config`、`test_prod_accepts_exactly_32_char_secret` 覆盖 |
| 开发环境是否保持正常？ | **是**。3 个开发环境测试通过，本地 Token 不受影响 |
| 配置错误信息是否包含真实密钥？ | **否**。`test_error_message_does_not_leak_secret_value` 覆盖 |
| 是否影响 R10-A 密码哈希？ | **否**。92 个 R10-A/R1-R8 测试全部通过 |
| R10-B 是否达到验收条件？ | **是**。12 个新增测试覆盖全部要求场景，104 passed / 0 failed |

---

> **本轮边界**：仅执行 R10-B。未启动 R10-C/D/E 批次，等待人工验收。
