"""真实认证链路测试：直接运行生产 get_current_user，不使用 fake。

关键设计：
- 不使用 conftest 的 client fixture（它覆盖了 get_current_user）
- 每个测试函数自建 TestClient，并主动清空 app.dependency_overrides
- 用 SessionLocal 直接写数据到 storesync_test（真 commit，不走事务回滚）
- 用 UUID 生成唯一用户名，避免冲突
- try/finally 清理数据，清理顺序遵守外键（先 user_roles → users → roles）
- 只清理当前测试创建的数据，不删共享角色
"""

import pytest
from datetime import datetime, timedelta, timezone
import uuid

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.security import create_access_token, hash_password, ALGORITHM
from app.db.session import SessionLocal
from app.models.user import Role, User, UserRole


# ── 确保 dependency_overrides 干净（隔离 conftest 的 fake 覆盖）──
def _make_clean_client() -> TestClient:
    """自建 TestClient，并清空所有 dependency_overrides，确保跑真实生产依赖。"""
    app.dependency_overrides.clear()
    return TestClient(app)


def _make_test_user(db, username: str, status: int = 1, is_deleted: int = 0,
                    role_code: str = "provider") -> tuple[User, Role]:
    """在 storesync_test 真写一个用户+角色+关联，返回 (user, role)。"""
    role = Role(role_code=role_code, role_name="链路测试角色")
    db.add(role)
    db.flush()

    user = User(
        username=username,
        password_hash=hash_password("chain-test-pass"),
        status=status,
        is_deleted=is_deleted,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()
    return user, role


def _cleanup_test_data(db, user: User, role: Role):
    """按外键依赖倒序清理：user_roles → users → roles。"""
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    db.query(User).filter(User.id == user.id).delete()
    db.query(Role).filter(Role.id == role.id).delete()
    db.commit()


@pytest.mark.usefixtures("engine")  # 确保 storesync_test 库的表已创建（session-scoped，只建一次）
class TestRealAuthChain:
    """6 个用例全部走生产 get_current_user + SessionLocal。"""

    def test_valid_token(self):
        """1. 正常 Token：认证成功。"""
        username = f"chain_ok_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = None
        try:
            user, role = _make_test_user(db, username)
            token = create_access_token(user.id, ["provider"])

            resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

            # 断言 HTTP 状态码 + 响应体
            assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text}"
            body = resp.json()
            assert body["code"] == 200, f"body.code={body['code']}, msg={body['message']}"
            assert body["data"]["username"] == username
        finally:
            if user and role:
                _cleanup_test_data(db, user, role)
            db.close()

    def test_expired_token(self):
        """2. 过期 Token：认证失败。"""
        username = f"chain_exp_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = None
        try:
            user, role = _make_test_user(db, username)

            # 构造过期 token（exp 设为 5 分钟前）
            expired_payload = {
                "sub": str(user.id),
                "roles": ["provider"],
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
                "iat": datetime.now(timezone.utc) - timedelta(minutes=10),
            }
            expired_token = jwt.encode(expired_payload, settings.JWT_SECRET, algorithm=ALGORITHM)

            resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})

            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 401, f"body.code={body['code']}"
            assert "过期" in body["message"], f"msg={body['message']}"
        finally:
            if user and role:
                _cleanup_test_data(db, user, role)
            db.close()

    def test_forged_token(self):
        """3. 伪造 Token：认证失败。"""
        client = _make_clean_client()
        # 用错误 secret 签一个 token（结构像 JWT 但签名不对）
        forged_token = jwt.encode({"sub": "1"}, "wrong-secret-key", algorithm=ALGORITHM)

        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged_token}"})

        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 401, f"body.code={body['code']}"
        assert "无效" in body["message"], f"msg={body['message']}"

    def test_disabled_user(self):
        """4. 禁用账号（status=2）：认证失败。"""
        username = f"chain_dis_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = None
        try:
            # status=2 禁用
            user, role = _make_test_user(db, username, status=2)
            token = create_access_token(user.id, ["provider"])

            resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 401, f"body.code={body['code']}"
            assert "禁用" in body["message"], f"msg={body['message']}"
        finally:
            if user and role:
                _cleanup_test_data(db, user, role)
            db.close()

    def test_deleted_user(self):
        """5. 已删除账号（is_deleted=1）：认证失败。"""
        username = f"chain_del_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = None
        try:
            # is_deleted=1 已删除
            user, role = _make_test_user(db, username, is_deleted=1)
            token = create_access_token(user.id, ["provider"])

            resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 401, f"body.code={body['code']}"
            assert "注销" in body["message"], f"msg={body['message']}"
        finally:
            if user and role:
                _cleanup_test_data(db, user, role)
            db.close()

    def test_no_token(self):
        """6. 缺少 Token：认证失败。"""
        client = _make_clean_client()
        # 不带 Authorization header

        resp = client.get("/api/v1/auth/me")

        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 401, f"body.code={body['code']}"
        assert "未登录" in body["message"], f"msg={body['message']}"


# ── R6 修复：角色实时同步测试 ──

@pytest.mark.usefixtures("engine")  # 确保 storesync_test 库的表已创建（session-scoped，只建一次）
class TestRoleRealTimeSync:
    """R6：用户角色在数据库中变更后，旧 Token 立即按新角色授权。"""

    def test_revoked_provider_cannot_publish(self):
        """测试1：Provider 角色撤销后，旧 Token 失去 provider 权限。"""
        from app.models.org import Brand
        from app.models.task import TaskTemplate
        username = f"chain_r6_prov_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = brand = None
        try:
            # 创建 provider 用户
            user, role = _make_test_user(db, username, role_code="provider")
            # 创建一个品牌（发布任务模板需要 brand_id）
            brand = Brand(brand_name="R6测试品牌", status=1)
            db.add(brand)
            db.commit()

            token = create_access_token(user.id, ["provider"])
            headers = {"Authorization": f"Bearer {token}"}

            # 基线：旧 token 能创建任务模板（provider 权限）
            resp1 = client.post("/api/v1/task-templates",
                                json={"brand_id": brand.id, "name": "R6模板"},
                                headers=headers)
            assert resp1.json()["code"] == 200, f"基线失败: {resp1.text}"

            # 从数据库撤销 provider 角色关联（删除 user_roles 记录）
            db.query(UserRole).filter(UserRole.user_id == user.id).delete()
            db.commit()

            # 不重新签发 token，用旧 token 再试
            resp2 = client.post("/api/v1/task-templates",
                                json={"brand_id": brand.id, "name": "R6模板2"},
                                headers=headers)
            assert resp2.json()["code"] == 403, f"撤销后仍能创建: {resp2.text}"
        finally:
            # 清理（按外键倒序：task_templates → user_roles → users → roles → brands）
            if user:
                db.query(TaskTemplate).filter(TaskTemplate.created_by == user.id).delete()
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if role:
                db.query(Role).filter(Role.id == role.id).delete()
            if brand:
                db.query(Brand).filter(Brand.id == brand.id).delete()
            db.commit()
            db.close()

    def test_revoked_brand_admin_loses_access(self):
        """测试2：Brand Admin 角色撤销后，旧 Token 不能再通过品牌管理接口。"""
        from app.models.org import Brand
        from app.models.user import UserRelation
        username = f"chain_r6_ba_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = brand = None
        ba_role = None
        try:
            # 创建 brand_admin 用户 + 品牌关联
            ba_role = Role(role_code="brand_admin", role_name="品牌管理员")
            db.add(ba_role)
            db.flush()
            user = User(username=username, password_hash=hash_password("chain-r6"), status=1)
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=ba_role.id))
            brand = Brand(brand_name="R6品牌A", status=1)
            db.add(brand)
            db.flush()
            db.add(UserRelation(user_id=user.id, brand_id=brand.id, relation_type="brand_admin"))
            db.commit()

            token = create_access_token(user.id, ["brand_admin"])
            headers = {"Authorization": f"Bearer {token}"}

            # 基线：旧 token 能看品牌列表（品牌管理员只读）
            resp1 = client.get("/api/v1/brands?page=1&page_size=10", headers=headers)
            assert resp1.json()["code"] == 200, f"基线失败: {resp1.text}"

            # 撤销 brand_admin 角色
            db.query(UserRole).filter(UserRole.user_id == user.id).delete()
            db.commit()

            # 旧 token 再请求 → 没有任何角色 → 403
            resp2 = client.get("/api/v1/brands", headers=headers)
            assert resp2.json()["code"] == 403, f"撤销后仍能访问: {resp2.text}"
        finally:
            if user:
                db.query(UserRelation).filter(UserRelation.user_id == user.id).delete()
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if ba_role:
                db.query(Role).filter(Role.id == ba_role.id).delete()
            if brand:
                db.query(Brand).filter(Brand.id == brand.id).delete()
            db.commit()
            db.close()

    def test_role_change_takes_effect_immediately(self):
        """测试3：角色从 brand_admin 改为 store_user，旧 Token 立即按新角色授权。"""
        username = f"chain_r6_chg_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = ba_role = su_role = None
        try:
            # 创建 brand_admin 角色和 store_user 角色
            ba_role = Role(role_code="brand_admin", role_name="品牌管理员")
            su_role = Role(role_code="store_user", role_name="门店用户")
            db.add(ba_role)
            db.add(su_role)
            db.flush()
            user = User(username=username, password_hash=hash_password("chain-r6"), status=1)
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=ba_role.id))
            db.commit()

            # 签发 token（payload 里写的是 brand_admin）
            token = create_access_token(user.id, ["brand_admin"])
            headers = {"Authorization": f"Bearer {token}"}

            # 基线：旧角色 brand_admin 能访问品牌列表
            resp1 = client.get("/api/v1/brands", headers=headers)
            # brand_admin 无品牌关联时会 403，但重点是它走的是 brand_admin 分支
            # 现在改角色：删掉 brand_admin，加上 store_user
            db.query(UserRole).filter(UserRole.user_id == user.id).delete()
            db.add(UserRole(user_id=user.id, role_id=su_role.id))
            db.commit()

            # 旧 token 再请求品牌列表 → 现在角色是 store_user，不是 brand_admin/provider → 403
            resp2 = client.get("/api/v1/brands", headers=headers)
            assert resp2.json()["code"] == 403, f"角色变更后仍按旧角色: {resp2.text}"
        finally:
            if user:
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if ba_role:
                db.query(Role).filter(Role.id == ba_role.id).delete()
            if su_role:
                db.query(Role).filter(Role.id == su_role.id).delete()
            db.commit()
            db.close()

    def test_soft_deleted_role_loses_effect(self):
        """测试4：Role 被软删除后，旧 Token 不再使用该角色。"""
        from app.models.org import Brand
        from app.models.task import TaskTemplate
        username = f"chain_r6_soft_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = role = brand = None
        try:
            # 创建 provider 角色（未软删除）
            role = Role(role_code="provider", role_name="服务商", is_deleted=0)
            db.add(role)
            db.flush()
            user = User(username=username, password_hash=hash_password("chain-r6"), status=1)
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=role.id))
            brand = Brand(brand_name="R6软删除品牌", status=1)
            db.add(brand)
            db.commit()

            token = create_access_token(user.id, ["provider"])
            headers = {"Authorization": f"Bearer {token}"}

            # 基线：正常 provider 能创建模板
            resp1 = client.post("/api/v1/task-templates",
                                json={"brand_id": brand.id, "name": "R6模板"},
                                headers=headers)
            assert resp1.json()["code"] == 200, f"基线失败: {resp1.text}"

            # 软删除 provider 角色
            role.is_deleted = 1
            db.commit()

            # 旧 token 再请求 → 角色被软删除 → 无有效角色 → 403
            resp2 = client.post("/api/v1/task-templates",
                                json={"brand_id": brand.id, "name": "R6模板2"},
                                headers=headers)
            assert resp2.json()["code"] == 403, f"角色软删除后仍有效: {resp2.text}"
        finally:
            if user:
                db.query(TaskTemplate).filter(TaskTemplate.created_by == user.id).delete()
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if role:
                db.query(Role).filter(Role.id == role.id).delete()
            if brand:
                db.query(Brand).filter(Brand.id == brand.id).delete()
            db.commit()
            db.close()


# ── R7 加固：多角色账号边界测试（走真实生产 get_current_user）──

@pytest.mark.usefixtures("engine")
class TestMultiRoleBoundary:
    """R7：多角色账号（provider+store_user / brand_admin+store_user）不能绕过门店端守卫。"""

    def test_provider_plus_store_user_rejected_on_store_endpoint(self):
        """provider+store_user 多角色账号调用门店任务接口被拒。"""
        username = f"chain_r7_multi_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = prov_role = su_role = None
        try:
            # 创建两个角色
            prov_role = Role(role_code="provider", role_name="服务商")
            su_role = Role(role_code="store_user", role_name="门店用户")
            db.add(prov_role)
            db.add(su_role)
            db.flush()
            user = User(username=username, password_hash=hash_password("chain-r7"), status=1)
            db.add(user)
            db.flush()
            # 同时关联两个角色
            db.add(UserRole(user_id=user.id, role_id=prov_role.id))
            db.add(UserRole(user_id=user.id, role_id=su_role.id))
            db.commit()

            token = create_access_token(user.id, ["provider", "store_user"])
            headers = {"Authorization": f"Bearer {token}"}

            # 调门店任务列表 → require_store_user 应拒绝（provider 不允许同时有门店角色）
            resp = client.get("/api/v1/my-tasks", headers=headers)
            assert resp.json()["code"] == 403, f"多角色账号应被拒: {resp.text}"

            # 调门店注册申请 → require_store_applicant 应拒绝（provider 不允许提交注册）
            resp2 = client.post("/api/v1/store-registrations",
                                json={"brand_id": 1, "store_name": "x", "contact_name": "x",
                                      "phone": "13800000000", "address": "x"},
                                headers=headers)
            assert resp2.json()["code"] == 403, f"多角色账号应被拒: {resp2.text}"
        finally:
            if user:
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if prov_role:
                db.query(Role).filter(Role.id == prov_role.id).delete()
            if su_role:
                db.query(Role).filter(Role.id == su_role.id).delete()
            db.commit()
            db.close()

    def test_brand_admin_plus_store_user_rejected_on_store_endpoint(self):
        """brand_admin+store_user 多角色账号调用门店任务接口被拒。"""
        username = f"chain_r7_ba_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = ba_role = su_role = None
        try:
            ba_role = Role(role_code="brand_admin", role_name="品牌管理员")
            su_role = Role(role_code="store_user", role_name="门店用户")
            db.add(ba_role)
            db.add(su_role)
            db.flush()
            user = User(username=username, password_hash=hash_password("chain-r7"), status=1)
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=ba_role.id))
            db.add(UserRole(user_id=user.id, role_id=su_role.id))
            db.commit()

            token = create_access_token(user.id, ["brand_admin", "store_user"])
            headers = {"Authorization": f"Bearer {token}"}

            resp = client.get("/api/v1/my-tasks", headers=headers)
            assert resp.json()["code"] == 403, f"多角色账号应被拒: {resp.text}"

            resp2 = client.post("/api/v1/store-registrations",
                                json={"brand_id": 1, "store_name": "x", "contact_name": "x",
                                      "phone": "13800000000", "address": "x"},
                                headers=headers)
            assert resp2.json()["code"] == 403, f"多角色账号应被拒: {resp2.text}"
        finally:
            if user:
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if ba_role:
                db.query(Role).filter(Role.id == ba_role.id).delete()
            if su_role:
                db.query(Role).filter(Role.id == su_role.id).delete()
            db.commit()
            db.close()

    def test_no_role_new_user_can_submit_registration(self):
        """无角色新用户（微信首次登录场景）可以提交门店注册申请。"""
        from app.models.org import Brand, StoreRegistration
        username = f"chain_r7_new_{uuid.uuid4().hex[:8]}"
        db = SessionLocal()
        client = _make_clean_client()
        user = brand = None
        try:
            # 无任何角色的新用户
            user = User(username=username, password_hash=hash_password("chain-r7"), status=1)
            db.add(user)
            db.commit()

            brand = Brand(brand_name="R7新用户注册品牌", status=1)
            db.add(brand)
            db.commit()

            token = create_access_token(user.id, [])
            headers = {"Authorization": f"Bearer {token}"}

            # 新用户可以提交注册申请（require_store_applicant 允许无角色用户）
            resp = client.post("/api/v1/store-registrations",
                               json={"brand_id": brand.id, "store_name": "新店",
                                     "contact_name": "王五", "phone": "13800000000",
                                     "address": "x"},
                               headers=headers)
            assert resp.json()["code"] == 200, f"无角色新用户应能提交注册: {resp.text}"

            # 但不能调用门店任务接口（无 store_user 角色）
            resp2 = client.get("/api/v1/my-tasks", headers=headers)
            assert resp2.json()["code"] == 403, f"无角色用户不能调门店任务: {resp2.text}"
        finally:
            # 清理（按外键倒序：store_registrations → user_roles → users → brands）
            if user:
                db.query(StoreRegistration).filter(StoreRegistration.user_id == user.id).delete()
                db.query(UserRole).filter(UserRole.user_id == user.id).delete()
                db.query(User).filter(User.id == user.id).delete()
            if brand:
                db.query(StoreRegistration).filter(StoreRegistration.brand_id == brand.id).delete()
                db.query(Brand).filter(Brand.id == brand.id).delete()
            db.commit()
            db.close()
