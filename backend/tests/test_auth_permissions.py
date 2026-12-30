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


class TestStoreEndpointsR7:
    """R7 加固：门店端接口角色权限测试。

    覆盖：
    - provider 不能提交门店注册申请
    - brand_admin 不能提交门店注册申请
    - provider 不能调用门店任务接口（my-tasks / draft / submit）
    - brand_admin 不能调用门店任务接口
    - store_user 可以调用门店任务接口（正向）
    """

    # ── 门店注册接口（require_store_applicant）──

    def test_provider_cannot_submit_registration(self, client, provider_user):
        """provider 不能提交门店注册申请。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/store-registrations",
                           json={"brand_id": 1, "store_name": "x", "contact_name": "x",
                                 "phone": "13800000000", "address": "x"},
                           headers=headers)
        assert resp.json()["code"] == 403, f"provider 应被拒: {resp.text}"

    def test_brand_admin_cannot_submit_registration(self, client, brand_admin_user):
        """brand_admin 不能提交门店注册申请。"""
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.post("/api/v1/store-registrations",
                           json={"brand_id": 1, "store_name": "x", "contact_name": "x",
                                 "phone": "13800000000", "address": "x"},
                           headers=headers)
        assert resp.json()["code"] == 403, f"brand_admin 应被拒: {resp.text}"

    # ── 门店任务接口（require_store_user）──

    def test_provider_cannot_list_my_tasks(self, client, provider_user):
        """provider 不能调用门店任务列表。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.get("/api/v1/my-tasks", headers=headers)
        assert resp.json()["code"] == 403, f"provider 应被拒: {resp.text}"

    def test_brand_admin_cannot_list_my_tasks(self, client, brand_admin_user):
        """brand_admin 不能调用门店任务列表。"""
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.get("/api/v1/my-tasks", headers=headers)
        assert resp.json()["code"] == 403, f"brand_admin 应被拒: {resp.text}"

    def test_provider_cannot_save_draft(self, client, provider_user):
        """provider 不能保存门店草稿。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.put("/api/v1/my-tasks/1/draft",
                          json={"content_json": {}},
                          headers=headers)
        assert resp.json()["code"] == 403, f"provider 应被拒: {resp.text}"

    def test_brand_admin_cannot_save_draft(self, client, brand_admin_user):
        """brand_admin 不能保存门店草稿。"""
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.put("/api/v1/my-tasks/1/draft",
                          json={"content_json": {}},
                          headers=headers)
        assert resp.json()["code"] == 403, f"brand_admin 应被拒: {resp.text}"

    def test_provider_cannot_submit_task(self, client, provider_user):
        """provider 不能正式提交门店任务。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/my-tasks/1/submit",
                           json={"content_json": {}},
                           headers=headers)
        assert resp.json()["code"] == 403, f"provider 应被拒: {resp.text}"

    def test_brand_admin_cannot_submit_task(self, client, brand_admin_user):
        """brand_admin 不能正式提交门店任务。"""
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.post("/api/v1/my-tasks/1/submit",
                           json={"content_json": {}},
                           headers=headers)
        assert resp.json()["code"] == 403, f"brand_admin 应被拒: {resp.text}"

    def test_store_user_can_access_my_tasks(self, client, store_user):
        """store_user 可以访问门店任务列表（正向，走到 service 层）。"""
        headers = login(client, "store_user_test", "pass123")
        resp = client.get("/api/v1/my-tasks", headers=headers)
        # 通过 require_store_user 守卫，进入 service 层
        # store_user 无门店关联时 service 层会报业务错误，不是权限错误
        assert resp.json()["code"] != 403, f"store_user 不应被守卫拒: {resp.text}"
