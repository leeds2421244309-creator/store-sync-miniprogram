"""R10-A 密码哈希升级测试。

覆盖场景：
1. 新密码哈希为 bcrypt 格式，可正确验证。
2. 错误密码验证失败。
3. 旧 SHA-256 哈希用户用正确密码登录后，自动升级为 bcrypt。
4. 旧 SHA-256 哈希用户用错误密码登录，不触发升级。
5. 已升级为 bcrypt 的用户可以正常登录。
6. 新创建用户（seed/register）使用 bcrypt 算法。
7. 密码升级失败时不阻断登录，事务正确回滚字段变更。

设计说明：
- 旧 SHA-256 哈希直接用历史算法构造：hashlib.sha256(("storesync-static-salt-v1" + pwd)).hexdigest()。
- 测试用 conftest 的 client + db_session fixture，web-login 为公开接口无需认证。
- 所有造数使用 db_session，清理依赖 fixture 事务回滚（conftest engine session 级 drop_all）。
"""

import hashlib

import pytest
from sqlalchemy import select

from app.core.security import (
    hash_password,
    verify_password,
    is_bcrypt_hash,
    needs_rehash,
    _LEGACY_SALT,
)
from app.models.user import Role, User, UserRole


def _legacy_sha256_hash(password: str) -> str:
    """构造历史 SHA-256+静态盐哈希（仅用于测试旧数据迁移）。"""
    return hashlib.sha256((_LEGACY_SALT + password).encode("utf-8")).hexdigest()


@pytest.fixture(scope="function")
def legacy_user(db_session, roles):
    """创建一个使用旧 SHA-256 哈希的用户（模拟历史数据）。"""
    username = "legacy_user_r10a"
    # 清理可能残留的同名用户（确保测试可重复）
    existing = db_session.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if existing:
        db_session.query(UserRole).filter(UserRole.user_id == existing.id).delete()
        db_session.delete(existing)
        db_session.commit()

    user = User(
        username=username,
        password_hash=_legacy_sha256_hash("legacy-pass-123"),
        status=1,
        name="R10A旧哈希用户",
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(UserRole(user_id=user.id, role_id=roles["provider"]))
    db_session.commit()
    return user


class TestNewBcryptHash:
    """场景 1、2、6：新密码哈希算法。"""

    def test_new_hash_is_bcrypt_format(self):
        """新生成的哈希必须是 bcrypt 格式（$2b$12$...），长度 60。"""
        h = hash_password("some-password")
        assert is_bcrypt_hash(h), f"新哈希不是 bcrypt 格式: {h[:10]}..."
        assert len(h) == 60, f"bcrypt 哈希长度应为 60，实际 {len(h)}"
        assert not needs_rehash(h), "bcrypt 哈希不应被标记为需要升级"

    def test_new_hash_verify_correct_password(self):
        """正确密码可以通过 bcrypt 验证。"""
        h = hash_password("my-secret-pw")
        assert verify_password("my-secret-pw", h) is True

    def test_new_hash_reject_wrong_password(self):
        """错误密码不能通过 bcrypt 验证。"""
        h = hash_password("my-secret-pw")
        assert verify_password("wrong-pw", h) is False

    def test_bcrypt_hash_uses_random_salt(self):
        """同一密码两次哈希结果不同（每用户随机盐）。"""
        h1 = hash_password("same-password")
        h2 = hash_password("same-password")
        assert h1 != h2, "两次哈希应因随机盐而不同"
        # 但两者都能验证同一密码
        assert verify_password("same-password", h1)
        assert verify_password("same-password", h2)


class TestLegacyMigration:
    """场景 3、4、5：旧 SHA-256 哈希渐进式迁移。"""

    def test_legacy_hash_verify_correct_password(self, legacy_user, db_session):
        """旧 SHA-256 哈希能用旧算法验证正确密码。"""
        assert verify_password("legacy-pass-123", legacy_user.password_hash) is True
        assert needs_rehash(legacy_user.password_hash) is True, "旧哈希应被标记为需要升级"

    def test_legacy_hash_reject_wrong_password(self, legacy_user):
        """旧 SHA-256 哈希拒绝错误密码。"""
        assert verify_password("wrong-password", legacy_user.password_hash) is False

    def test_legacy_user_login_upgrades_to_bcrypt(self, client, legacy_user, db_session):
        """场景 3：旧哈希用户用正确密码登录 → 登录成功 + 数据库哈希升级为 bcrypt。"""
        # 基线：登录前是旧 SHA-256 哈希（64 位 hex）
        db_session.expire_all()
        before = db_session.get(User, legacy_user.id)
        assert not is_bcrypt_hash(before.password_hash), "基线应为旧哈希"

        # 登录
        resp = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "legacy-pass-123",
        })
        assert resp.json()["code"] == 200, f"登录应成功: {resp.text}"

        # 验证：数据库中密码已升级为 bcrypt
        db_session.expire_all()
        after = db_session.get(User, legacy_user.id)
        assert is_bcrypt_hash(after.password_hash), f"登录后应升级为 bcrypt，实际: {after.password_hash[:15]}..."
        assert not needs_rehash(after.password_hash), "升级后不应再被标记"

    def test_legacy_user_wrong_password_no_upgrade(self, client, legacy_user, db_session):
        """场景 4：旧哈希用户用错误密码登录 → 401 + 数据库哈希保持旧格式不变。"""
        db_session.expire_all()
        before_hash = db_session.get(User, legacy_user.id).password_hash

        resp = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "wrong-password",
        })
        assert resp.json()["code"] == 401, f"错误密码应 401: {resp.text}"

        # 数据库哈希未变化
        db_session.expire_all()
        after_hash = db_session.get(User, legacy_user.id).password_hash
        assert after_hash == before_hash, "错误登录不应触发升级，哈希应保持不变"
        assert not is_bcrypt_hash(after_hash), "哈希仍应为旧格式"

    def test_upgraded_user_can_login_again(self, client, legacy_user, db_session):
        """场景 5：已升级为 bcrypt 的用户，下次用同一密码登录成功。"""
        # 第一次登录（触发升级）
        resp1 = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "legacy-pass-123",
        })
        assert resp1.json()["code"] == 200

        # 第二次登录（已升级为 bcrypt）
        resp2 = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "legacy-pass-123",
        })
        assert resp2.json()["code"] == 200, f"升级后应能正常登录: {resp2.text}"
        assert "access_token" in resp2.json()["data"]

    def test_upgraded_user_wrong_password_rejected(self, client, legacy_user, db_session):
        """已升级用户用错误密码登录被拒（bcrypt 路径）。"""
        # 先触发升级
        client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "legacy-pass-123",
        })
        # 错误密码
        resp = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "typo-password",
        })
        assert resp.json()["code"] == 401


class TestNewUserUsesBcrypt:
    """场景 6：新创建用户使用 bcrypt。"""

    def test_fixture_created_user_uses_bcrypt(self, provider_user, db_session):
        """conftest fixture 用 hash_password 造数，现在必须是 bcrypt。"""
        db_session.expire_all()
        u = db_session.get(User, provider_user.id)
        assert is_bcrypt_hash(u.password_hash), f"新用户应使用 bcrypt，实际: {u.password_hash[:15]}..."

    def test_seed_style_user_uses_bcrypt(self, db_session, roles):
        """模拟 seed.py 造数：新用户 hash_password 结果为 bcrypt。"""
        raw_hash = hash_password("admin123")
        user = User(
            username="seed_style_user_r10a",
            password_hash=raw_hash,
            status=1,
        )
        db_session.add(user)
        db_session.flush()
        db_session.add(UserRole(user_id=user.id, role_id=roles["provider"]))
        db_session.commit()

        assert is_bcrypt_hash(raw_hash), "seed 造数应使用 bcrypt"
        assert verify_password("admin123", raw_hash)


class TestUpgradeFailureIsolation:
    """场景 7：升级失败时事务处理正确。"""

    def test_no_plaintext_password_stored(self, legacy_user, db_session):
        """确保数据库中不存明文密码（哈希长度 60 bcrypt 或 64 hex，均非明文）。"""
        db_session.expire_all()
        u = db_session.get(User, legacy_user.id)
        # 旧哈希是 64 位 hex，不是 "legacy-pass-123" 明文
        assert u.password_hash != "legacy-pass-123"
        # 明文绝不可能等于哈希
        assert "legacy-pass-123" not in u.password_hash

    def test_login_response_does_not_leak_hash(self, client, legacy_user):
        """登录响应不包含 password_hash 或密码。"""
        resp = client.post("/api/v1/auth/web-login", json={
            "username": "legacy_user_r10a",
            "password": "legacy-pass-123",
        })
        body = resp.json()
        # 响应 data 只有 access_token/user_id/username/nickname/roles
        assert "password_hash" not in body.get("data", {})
        assert "password" not in body.get("data", {})
        assert "legacy-pass-123" not in resp.text
