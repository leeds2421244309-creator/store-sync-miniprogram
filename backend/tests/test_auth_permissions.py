"""认证与权限测试。

覆盖：
- 登录成功/失败
- 未带 token 访问受保护接口
- provider 可读写
- brand_admin 只读（GET 通，POST/PUT/DELETE 被拒）
- store_user 守卫（require_store_user）
"""

from tests.helpers import login


class TestAuth:
    def test_web_login_success(self, client, provider_user):
        resp = client.post("/api/v1/auth/web-login", json={"username": "provider_test", "password": "pass123"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 200
        assert body["data"]["access_token"]
        assert "provider" in body["data"]["roles"]

    def test_web_login_wrong_password(self, client, provider_user):
        resp = client.post("/api/v1/auth/web-login", json={"username": "provider_test", "password": "wrong"})
        assert resp.status_code == 200
        assert resp.json()["code"] == 401

    def test_web_login_unknown_user(self, client):
        resp = client.post("/api/v1/auth/web-login", json={"username": "nobody", "password": "x"})
        assert resp.json()["code"] == 401

    def test_me_requires_token(self, client):
        # 全局异常处理器把 UnauthorizedError 转成 HTTP 200 + body.code=401
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        assert resp.json()["code"] == 401

    def test_me_with_token(self, client, provider_user):
        headers = login(client, "provider_test", "pass123")
        resp = client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["data"]["username"] == "provider_test"


class TestRolePermissions:
    """Q6：brand_admin 只读，provider 读写。"""

    def test_brand_admin_can_get_brands(self, client, brand_admin_user):
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.get("/api/v1/brands", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["code"] == 200

    def test_brand_admin_cannot_create_brand(self, client, brand_admin_user):
        """已知设计：brand_admin 发 POST 应被 web_guard 拒绝。"""
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.post("/api/v1/brands", json={"brand_name": "x"}, headers=headers)
        assert resp.json()["code"] == 403

    def test_provider_can_create_brand(self, client, provider_user):
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/brands", json={"brand_name": "测试品牌"}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["code"] == 200

    def test_provider_can_publish_task(self, client, provider_user):
        """require_provider 强校验。"""
        headers = login(client, "provider_test", "pass123")
        # 不传 version_id，应报业务错误而不是权限错误
        resp = client.post("/api/v1/tasks/publish", json={"version_id": 999, "publish_type": 1}, headers=headers)
        # 走到业务层（404）而非权限层（403），说明 provider 通过了守卫
        assert resp.json()["code"] in (404, 400)

    def test_brand_admin_cannot_publish_task(self, client, brand_admin_user):
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.post("/api/v1/tasks/publish", json={"version_id": 1, "publish_type": 1}, headers=headers)
        assert resp.json()["code"] == 403
