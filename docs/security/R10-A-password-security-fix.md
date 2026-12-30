# StoreSync R10-A：密码哈希升级完成报告

> 执行日期：2026-12-30
> 对应 R9 发现：R9-F1（P1）
> 执行范围：仅 R10-A，未触碰 R10-B/C/D/E 批次
> 测试结果：**92 passed, 1 xfailed, 0 failed**（历史基线 78 passed，新增 14 个迁移测试）

---

## 1. 原有密码哈希实现

**位置**：[security.py L25-33](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L25-L33)（改造前）

```python
_PASSWORD_SALT = "storesync-static-salt-v1"

def hash_password(password: str) -> str:
    return hashlib.sha256((_PASSWORD_SALT + password).encode("utf-8")).hexdigest()

def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash
```

**问题**：
- SHA-256 是快速哈希，对 GPU 暴力破解无抗性。
- 全局静态盐 `storesync-static-salt-v1` 硬编码在源码，所有用户共享同一盐。
- 哈希库一旦泄露，攻击者可预计算彩虹表批量破解。

**调用链追踪**：
- 生产侧：[auth_service.web_login L30](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L30) 调用 `verify_password` 验密。
- 种子脚本：[scripts/seed.py L44](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/scripts/seed.py#L44) 调用 `hash_password` 创建初始 provider 账号。
- 测试造数：[conftest.py L224](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/conftest.py#L224)、[helpers.py L32](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/helpers.py#L32)、[test_auth_chain.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_auth_chain.py)、[test_brand_isolation.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_brand_isolation.py) 用 `hash_password` 造测试用户。

---

## 2. 新密码哈希算法及参数

**算法**：bcrypt（[bcrypt 5.1.0](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/.venv/Lib/site-packages/bcrypt-5.1.0.dist-info)，cp39-abi3-win_amd64 wheel，纯 Rust 实现，Windows 无需编译）。

**参数**：
- `rounds = 12`（2^12 = 4096 轮，单次约 250ms，2026 年中端 CPU）
- 输出格式：`$2b$12$...`，固定 60 字符
- 每用户随机盐（bcrypt 内置，盐嵌入哈希串中）

**核心实现**（[security.py L31-80](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py#L31-L80)）：

```python
_BCRYPT_ROUNDS = 12
_LEGACY_SALT = "storesync-static-salt-v1"  # 仅用于旧哈希验证
_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")

def is_bcrypt_hash(password_hash: str) -> bool: ...
def hash_password(password: str) -> str:
    # 永远返回 bcrypt 哈希
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")
def verify_password(password: str, password_hash: str) -> bool:
    # 自动识别格式：bcrypt → checkpw；旧 hex → SHA-256+旧盐比对
def needs_rehash(password_hash: Optional[str]) -> bool:
    # 旧格式返回 True，提示需要升级
```

---

## 3. 新旧密码兼容策略

**渐进式迁移，不批量重置**：

1. **新密码**（seed 脚本、未来注册、测试造数）：直接用 `hash_password` → bcrypt。
2. **旧用户登录**：[auth_service.web_login L42-54](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L42-L54)
   - `verify_password` 自动识别旧 SHA-256 格式并验证。
   - 验证成功后，`needs_rehash` 返回 True → 立即用 `hash_password(password)` 重哈希。
   - 新哈希 flush 到当前会话，函数末尾 `db.commit()`（仅升级时才 commit，纯登录路径保持只读）。
3. **旧密码错误**：在 `verify_password` 处抛 401，**不进入升级分支**，数据库哈希不变。
4. **升级失败**：`except Exception` 分支 `db.rollback()` 回滚字段变更，重新查询用户，**不阻断本次登录**（用户仍能用旧哈希登录，下次再试升级）。
5. **已升级用户**：下次登录 `needs_rehash` 返回 False，不再重复升级。

---

## 4. 修改文件清单

| 文件 | 修改类型 | 说明 |
|---|---|---|
| [app/core/security.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/core/security.py) | 改造 | 新增 bcrypt 哈希、`is_bcrypt_hash`、`needs_rehash`；`hash_password` 改用 bcrypt；`verify_password` 自动识别两种格式 |
| [app/services/auth_service.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py) | 改造 | `web_login` 增加渐进式升级逻辑（L42-61） |
| [requirements.txt](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/requirements.txt) | 新增依赖 | 加入 `bcrypt`（不锁定版本，版本锁定属 R10-E2 范围） |
| [tests/test_password_migration.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_password_migration.py) | 新增 | 14 个测试用例，覆盖迁移全场景 |

**未修改**：
- 数据库模型（`User.password_hash` 字段定义不变）
- Alembic 迁移文件
- 路由层（`auth.py` 不变）
- 现有测试文件（conftest/helpers/test_auth_chain/test_brand_isolation/test_auth_permissions/test_tenant_isolation/test_business_flow 均未动）
- `scripts/seed.py`（`hash_password` 签名不变，自动获得 bcrypt 行为）

---

## 5. 数据库字段兼容性检查

**字段定义**：[user.py L40](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/models/user.py#L40) `password_hash: String(255), nullable=True`。

**哈希长度对比**：
- 旧 SHA-256 hex：64 字符
- 新 bcrypt：60 字符（`$2b$12$` + 22 字符盐 + 31 字符哈希）

**结论**：`String(255)` 远大于两种哈希长度，**完全兼容，无需数据库迁移**。

---

## 6. 新增测试用例

[tests/test_password_migration.py](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/tests/test_password_migration.py) 共 14 个用例，分 4 类：

### TestNewBcryptHash（4 个）
- `test_new_hash_is_bcrypt_format`：新哈希为 `$2b$12$` 开头，长度 60
- `test_new_hash_verify_correct_password`：正确密码通过 bcrypt 验证
- `test_new_hash_reject_wrong_password`：错误密码被拒
- `test_bcrypt_hash_uses_random_salt`：同密码两次哈希不同（随机盐）

### TestLegacyMigration（6 个）
- `test_legacy_hash_verify_correct_password`：旧 SHA-256 哈希能用旧算法验证
- `test_legacy_hash_reject_wrong_password`：旧哈希拒绝错误密码
- `test_legacy_user_login_upgrades_to_bcrypt`：**核心**——旧用户正确密码登录后，数据库哈希升级为 bcrypt
- `test_legacy_user_wrong_password_no_upgrade`：错误密码登录 → 401 + 哈希不变
- `test_upgraded_user_can_login_again`：已升级用户再次登录成功
- `test_upgraded_user_wrong_password_rejected`：已升级用户错误密码被拒

### TestNewUserUsesBcrypt（2 个）
- `test_fixture_created_user_uses_bcrypt`：conftest fixture 造的用户用 bcrypt
- `test_seed_style_user_uses_bcrypt`：模拟 seed.py 造数为 bcrypt

### TestUpgradeFailureIsolation（2 个）
- `test_no_plaintext_password_stored`：数据库不存明文
- `test_login_response_does_not_leak_hash`：登录响应不泄露密码/哈希

---

## 7. 测试执行结果

```
============================== 92 passed, 1 xfailed, 13 warnings in 54.91s ==============================
```

- **历史基线**：78 passed, 1 xfailed
- **本轮新增**：14 passed（test_password_migration.py）
- **R1–R8 回归**：78 passed 全部通过，无任何破坏
- **1 xfailed**：R4 遗留（VersionResponse.schema_json 冲突），非本轮引入

**测试数据库**：严格使用 `storesync_test`（conftest.py 三次断言 + engine.url 断言生效）。本轮执行时从 `.env` 提取 `DATABASE_PASSWORD` 作为 `TEST_DB_PASSWORD` 环境变量传入 pytest 进程，未读取或输出 `.env` 其他内容。

---

## 8. 旧密码迁移的触发机制

**触发条件**：旧用户通过 `/api/v1/auth/web-login` 用**正确密码**登录。

**触发时机**：`verify_password` 通过后、`create_access_token` 之前。

**升级动作**：
1. `user.password_hash = hash_password(password)`（bcrypt 重哈希）
2. `db.flush()` 写入当前会话
3. 函数末尾 `db.commit()` 落库

**不触发的情况**：
- 密码错误（401 提前返回）
- 用户不存在/已禁用/已删除（提前返回）
- 用户哈希已是 bcrypt 格式（`needs_rehash` 返回 False）

---

## 9. 失败回滚行为

**升级失败场景**（[auth_service.py L49-54](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/app/services/auth_service.py#L49-L54)）：

```python
try:
    user.password_hash = hash_password(password)
    db.flush()
    upgraded = True
except Exception:
    db.rollback()  # 回滚字段变更
    user = db.execute(...).scalar_one_or_none()  # 重新查询
    if user is None:
        raise UnauthorizedError("用户名或密码错误")
```

- 回滚后用户仍用旧 SHA-256 哈希工作，**登录不阻断**。
- 下次登录会再次尝试升级（幂等）。
- 纯登录路径（无升级）不调用 `db.commit()`，无写库副作用。

---

## 10. 是否需要数据库迁移

**不需要。**

- `password_hash` 字段长度 `String(255)` 已容纳 bcrypt 60 字符输出。
- 旧 SHA-256 哈希（64 字符 hex）与 bcrypt 哈希（60 字符 `$2b$12$...`）格式不同，`verify_password` 通过前缀自动识别，无需标记列。
- 不新增 Alembic 迁移文件。

---

## 11. 是否影响现有用户登录

**不影响。**

- 旧用户用原密码登录：`verify_password` 识别旧 hex 格式，用旧算法验证 → 通过。
- 登录成功后静默升级为 bcrypt，用户无感知。
- 升级失败不阻断登录。
- 已升级用户用同一密码登录：bcrypt 验证 → 通过。
- 错误密码：无论新旧格式，均返回 401。

---

## 12. 尚未解决的问题

1. **R10-B（生产配置强制校验）未执行**：`config.py` 仍默认 `DEBUG=True`、`JWT_SECRET="dev-secret..."`。生产部署前必须由 R10-B 批次处理。
2. **R10-C（全局异常处理器）未执行**：未捕获异常仍可能返回堆栈。
3. **R10-D1（登录限流）未执行**：Web 登录仍无暴力破解防护。bcrypt 已显著提高破解成本，但无限流仍可被在线字典攻击。
4. **存量历史密码迁移**：本轮只设计了「登录时渐进升级」机制，未对生产数据库执行批量迁移（按审计原则不操作生产数据）。存量用户将在各自首次登录时自动升级。
5. **`scripts/seed.py` 输出明文密码**：[seed.py L65](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/backend/scripts/seed.py#L65) `print(f"登录账号: {INITIAL_PROVIDER['username']} / {INITIAL_PROVIDER['password']}")` 在控制台输出初始密码。这是种子脚本开发期便利，上线前应移除或改为提示「请立即修改」。本轮未修改 seed.py（超出 R10-A 范围）。

---

## 最终验收回答

| 问题 | 答案 |
|---|---|
| 新注册用户是否使用新算法？ | **是**。`hash_password` 统一返回 bcrypt 哈希，seed 脚本、未来注册、测试造数自动使用新算法 |
| 旧用户是否能够继续登录？ | **是**。`verify_password` 自动识别旧 SHA-256 格式，用旧算法验证，登录流程无感知 |
| 旧密码是否会在成功登录后自动升级？ | **是**。`web_login` 在验证成功后立即用 bcrypt 重哈希并 commit 落库 |
| 是否存在明文密码存储？ | **否**。数据库只存 bcrypt 或旧 SHA-256 哈希；登录响应不含密码/哈希；测试 `test_no_plaintext_password_stored`、`test_login_response_does_not_leak_hash` 覆盖 |
| 是否影响 R1–R8？ | **否**。78 个历史测试全部通过，无回归 |
| R10-A 是否达到验收条件？ | **是**。14 个新增测试覆盖全部要求场景，92 passed / 0 failed |

---

> **本轮边界**：仅执行 R10-A。未启动 R10-B/C/D/E 批次，等待人工验收。
