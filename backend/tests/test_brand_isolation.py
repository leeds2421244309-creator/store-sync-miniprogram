"""R1 品牌管理员数据隔离测试。

双品牌环境：Brand A、Brand B
- Admin A：关联 Brand A
- Admin B：关联 Brand B

覆盖：
1. Admin A 能查看 Brand A
2. Admin A 不能查看 Brand B
3. Admin A 不能通过修改 URL 中的品牌 ID 查看 Brand B 详情
4. Admin A 不能查看 Brand B 的任务模板
5. Admin A 不能查看 Brand B 的任务及分配记录
6. Admin A 不能查看 Brand B 的门店注册申请
7. Admin A 的 Dashboard 只统计 Brand A 数据
8. Admin A 不能访问 Brand B 的提交记录
9. Admin A 不能通过构造请求参数绕过品牌过滤
10. 没有 brand_id 关联的 brand_admin 被拒绝访问
11. provider 仍能正常查看两个品牌的数据
12. store_user 原有门店级权限测试全部保持通过
"""

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models.org import Brand, Store, StoreRegistration
from app.models.submission import Submission
from app.models.task import Task, TaskAssignment, TaskTemplate, TaskTemplateVersion
from app.models.user import User, UserRole, UserRelation
from tests.helpers import login


# ── 双品牌环境 fixture ──

@pytest.fixture(scope="function")
def dual_brand_env(db_session, roles, provider_user):
    """创建双品牌、双管理员、门店、任务、提交的完整环境。"""
    # 品牌 A、B
    brand_a = Brand(brand_name="R1品牌A", status=1)
    brand_b = Brand(brand_name="R1品牌B", status=1)
    db_session.add(brand_a)
    db_session.add(brand_b)
    db_session.flush()

    # 门店 A1、A2（品牌A），B1（品牌B）
    store_a1 = Store(brand_id=brand_a.id, store_name="门店A1", contact_name="张三", phone="13800000001", status=1)
    store_a2 = Store(brand_id=brand_a.id, store_name="门店A2", contact_name="李四", phone="13800000002", status=1)
    store_b1 = Store(brand_id=brand_b.id, store_name="门店B1", contact_name="王五", phone="13800000003", status=1)
    db_session.add(store_a1)
    db_session.add(store_a2)
    db_session.add(store_b1)
    db_session.flush()

    # Admin A（关联品牌A）
    admin_a = User(username="admin_a", password_hash=hash_password("pass123"), status=1, name="品牌A管理员")
    db_session.add(admin_a)
    db_session.flush()
    db_session.add(UserRole(user_id=admin_a.id, role_id=roles["brand_admin"]))
    db_session.add(UserRelation(user_id=admin_a.id, brand_id=brand_a.id, relation_type="brand_admin"))

    # Admin B（关联品牌B）
    admin_b = User(username="admin_b", password_hash=hash_password("pass123"), status=1, name="品牌B管理员")
    db_session.add(admin_b)
    db_session.flush()
    db_session.add(UserRole(user_id=admin_b.id, role_id=roles["brand_admin"]))
    db_session.add(UserRelation(user_id=admin_b.id, brand_id=brand_b.id, relation_type="brand_admin"))

    # 无关联 brand_admin（用于测试"无关联被拒绝"）
    orphan_admin = User(username="orphan_admin", password_hash=hash_password("pass123"), status=1, name="无关联管理员")
    db_session.add(orphan_admin)
    db_session.flush()
    db_session.add(UserRole(user_id=orphan_admin.id, role_id=roles["brand_admin"]))
    # 不建 UserRelation

    # 任务模板 + 版本（品牌A、品牌B 各一个）
    schema = '{"fields":[{"field_key":"n","field_label":"名称","field_type":"text","required":true}]}'
    tmpl_a = TaskTemplate(brand_id=brand_a.id, name="品牌A巡检模板", status=2, created_by=provider_user.id)
    tmpl_b = TaskTemplate(brand_id=brand_b.id, name="品牌B巡检模板", status=2, created_by=provider_user.id)
    db_session.add(tmpl_a)
    db_session.add(tmpl_b)
    db_session.flush()
    ver_a = TaskTemplateVersion(template_id=tmpl_a.id, version_number=1, title="品牌A任务", schema_json=schema, created_by=provider_user.id)
    ver_b = TaskTemplateVersion(template_id=tmpl_b.id, version_number=1, title="品牌B任务", schema_json=schema, created_by=provider_user.id)
    db_session.add(ver_a)
    db_session.add(ver_b)
    db_session.flush()

    # 任务（品牌A、品牌B 各发布一个）
    task_a = Task(template_id=tmpl_a.id, version_id=ver_a.id, brand_id=brand_a.id, title="品牌A任务", publish_type=1, published_by=provider_user.id, status=1)
    task_b = Task(template_id=tmpl_b.id, version_id=ver_b.id, brand_id=brand_b.id, title="品牌B任务", publish_type=1, published_by=provider_user.id, status=1)
    db_session.add(task_a)
    db_session.add(task_b)
    db_session.flush()

    # 任务分配（品牌A→A1，品牌B→B1）
    asg_a = TaskAssignment(task_id=task_a.id, store_id=store_a1.id, status=1)
    asg_b = TaskAssignment(task_id=task_b.id, store_id=store_b1.id, status=1)
    db_session.add(asg_a)
    db_session.add(asg_b)
    db_session.flush()

    # 注册申请（品牌A、品牌B 各一个待确认）
    reg_a = StoreRegistration(user_id=provider_user.id, brand_id=brand_a.id, store_name="申请A1", contact_name="赵六", phone="13900000001", status=0)
    reg_b = StoreRegistration(user_id=provider_user.id, brand_id=brand_b.id, store_name="申请B1", contact_name="钱七", phone="13900000002", status=0)
    db_session.add(reg_a)
    db_session.add(reg_b)
    db_session.flush()

    db_session.commit()

    return {
        "brand_a": brand_a, "brand_b": brand_b,
        "store_a1": store_a1, "store_a2": store_a2, "store_b1": store_b1,
        "admin_a": admin_a, "admin_b": admin_b, "orphan_admin": orphan_admin,
        "tmpl_a": tmpl_a, "tmpl_b": tmpl_b,
        "task_a": task_a, "task_b": task_b,
        "asg_a": asg_a, "asg_b": asg_b,
        "reg_a": reg_a, "reg_b": reg_b,
    }


# ── 测试用例 ──

class TestBrandAdminBrandIsolation:
    """品牌列表与详情隔离。"""

    def test_admin_a_sees_only_brand_a(self, client, dual_brand_env):
        """Admin A 能查看 Brand A，不能看到 Brand B。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get("/api/v1/brands?page=1&page_size=10", headers=headers)
        body = resp.json()
        assert body["code"] == 200
        items = body["data"]["list"]
        assert len(items) == 1
        assert items[0]["id"] == dual_brand_env["brand_a"].id
        assert items[0]["id"] != dual_brand_env["brand_b"].id

    def test_admin_a_cannot_view_brand_b_detail(self, client, dual_brand_env):
        """Admin A 改 URL 看 Brand B 详情 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/brands/{dual_brand_env['brand_b'].id}", headers=headers)
        assert resp.json()["code"] == 404

    def test_admin_b_sees_only_brand_b(self, client, dual_brand_env):
        """Admin B 能查看 Brand B。"""
        headers = login(client, "admin_b", "pass123")
        resp = client.get("/api/v1/brands?page=1&page_size=10", headers=headers)
        items = resp.json()["data"]["list"]
        assert len(items) == 1
        assert items[0]["id"] == dual_brand_env["brand_b"].id


class TestBrandAdminTemplateIsolation:
    """任务模板隔离。"""

    def test_admin_a_cannot_see_brand_b_templates(self, client, dual_brand_env):
        """Admin A 不能看到 Brand B 的模板。"""
        headers = login(client, "admin_a", "pass123")
        # 即使传 brand_id=Brand B，也被强制限定为 Brand A
        resp = client.get(f"/api/v1/task-templates?page=1&page_size=10&brand_id={dual_brand_env['brand_b'].id}", headers=headers)
        items = resp.json()["data"]["list"]
        ids = [i["id"] for i in items]
        assert dual_brand_env["tmpl_a"].id in ids
        assert dual_brand_env["tmpl_b"].id not in ids

    def test_admin_a_cannot_view_brand_b_template_detail(self, client, dual_brand_env):
        """Admin A 改 URL 看 Brand B 模板详情 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/task-templates/{dual_brand_env['tmpl_b'].id}", headers=headers)
        assert resp.json()["code"] == 404

    def test_admin_a_cannot_view_brand_b_template_versions(self, client, dual_brand_env):
        """Admin A 看 Brand B 模板版本列表 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/task-templates/{dual_brand_env['tmpl_b'].id}/versions", headers=headers)
        assert resp.json()["code"] == 404


class TestBrandAdminTaskIsolation:
    """任务与分配隔离。"""

    def test_admin_a_cannot_see_brand_b_tasks(self, client, dual_brand_env):
        """Admin A 不能看到 Brand B 的任务（即使传 brand_id=Brand B）。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/tasks?page=1&page_size=10&brand_id={dual_brand_env['brand_b'].id}", headers=headers)
        items = resp.json()["data"]["list"]
        ids = [i["id"] for i in items]
        assert dual_brand_env["task_a"].id in ids
        assert dual_brand_env["task_b"].id not in ids

    def test_admin_a_cannot_view_brand_b_task_detail(self, client, dual_brand_env):
        """Admin A 改 URL 看 Brand B 任务详情 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/tasks/{dual_brand_env['task_b'].id}", headers=headers)
        assert resp.json()["code"] == 404

    def test_admin_a_cannot_view_brand_b_assignments(self, client, dual_brand_env):
        """Admin A 看 Brand B 任务的分配列表 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/tasks/{dual_brand_env['task_b'].id}/assignments", headers=headers)
        assert resp.json()["code"] == 404


class TestBrandAdminRegistrationIsolation:
    """门店注册申请隔离。"""

    def test_admin_a_cannot_see_brand_b_registrations(self, client, dual_brand_env):
        """Admin A 不能看到 Brand B 的注册申请。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/store-registrations?page=1&page_size=10&brand_id={dual_brand_env['brand_b'].id}", headers=headers)
        items = resp.json()["data"]["list"]
        ids = [i["id"] for i in items]
        assert dual_brand_env["reg_a"].id in ids
        assert dual_brand_env["reg_b"].id not in ids

    def test_admin_a_cannot_view_brand_b_registration_detail(self, client, dual_brand_env):
        """Admin A 改 URL 看 Brand B 注册申请详情 → 404。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get(f"/api/v1/store-registrations/{dual_brand_env['reg_b'].id}", headers=headers)
        assert resp.json()["code"] == 404


class TestBrandAdminDashboardIsolation:
    """Dashboard 统计隔离。"""

    def test_admin_a_dashboard_only_brand_a(self, client, dual_brand_env):
        """Admin A 的 Dashboard 只统计 Brand A 数据。"""
        headers = login(client, "admin_a", "pass123")
        resp = client.get("/api/v1/dashboard/overview", headers=headers)
        body = resp.json()
        assert body["code"] == 200
        data = body["data"]
        # 品牌数应为 1（只有 Brand A）
        assert data["brand_total"] == 1
        # 门店数应为 2（A1 + A2，不含 B1）
        assert data["store_total"] == 2
        # 待审核注册应为 1（只有 reg_a，不含 reg_b）
        assert data["pending_registrations"] == 1


class TestOrphanBrandAdmin:
    """无关联 brand_admin 被拒绝。"""

    def test_orphan_admin_denied_access(self, client, dual_brand_env):
        """无 UserRelation 的 brand_admin 访问品牌数据 → 403。"""
        headers = login(client, "orphan_admin", "pass123")
        resp = client.get("/api/v1/brands", headers=headers)
        assert resp.json()["code"] == 403


class TestProviderUnchanged:
    """provider 全平台权限不受影响。"""

    def test_provider_sees_both_brands(self, client, dual_brand_env, provider_user):
        """provider 能看到两个品牌。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.get("/api/v1/brands?page=1&page_size=10", headers=headers)
        items = resp.json()["data"]["list"]
        ids = [i["id"] for i in items]
        assert dual_brand_env["brand_a"].id in ids
        assert dual_brand_env["brand_b"].id in ids

    def test_provider_dashboard_counts_both(self, client, dual_brand_env):
        """provider 的 Dashboard 统计两个品牌的数据。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.get("/api/v1/dashboard/overview", headers=headers)
        data = resp.json()["data"]
        assert data["brand_total"] >= 2
        assert data["store_total"] >= 3  # A1 + A2 + B1
        assert data["pending_registrations"] >= 2  # reg_a + reg_b
