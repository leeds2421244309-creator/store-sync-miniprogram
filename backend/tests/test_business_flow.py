"""核心业务流程测试：品牌、门店注册、任务模板、发布、提交、审核。

覆盖用户要求的重点：
- 按品牌发布 / 按指定门店发布
- 已发布版本不可直接修改、创建新版本、历史版本保留
- 草稿保存/恢复、重复提交（版本号递增）
- 审核通过 / 退回、重复审核被拒
- 跨品牌数据隔离（已知缺陷用例 P4）
"""

import pytest
from tests.helpers import login, make_brand, make_store, make_user_with_store, make_template_with_version
from app.models.org import StoreRegistration
from app.models.task import Task, TaskAssignment


class TestBrandStore:
    def test_create_and_get_brand(self, client, provider_user, db_session):
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/brands", json={"brand_name": "连锁品牌"}, headers=headers)
        assert resp.json()["code"] == 200
        brand_id = resp.json()["data"]["id"]

        resp2 = client.get(f"/api/v1/brands/{brand_id}", headers=headers)
        assert resp2.json()["data"]["brand_name"] == "连锁品牌"

    def test_register_and_review_store(self, client, provider_user, store_user, db_session, roles):
        brand = make_brand(db_session, "门店注册测试品牌")
        db_session.commit()

        # R7 修复：门店注册申请必须由门店用户提交，provider 不能提交
        headers = login(client, "store_user_test", "pass123")

        reg_body = {
            "brand_id": brand.id, "store_name": "新店", "contact_name": "李四", "phone": "13900000000",
        }
        resp = client.post("/api/v1/store-registrations", json=reg_body, headers=headers)
        assert resp.json()["code"] == 200
        reg_id = resp.json()["data"]["id"]
        assert resp.json()["data"]["status"] == 0

        resp2 = client.post("/api/v1/store-registrations", json=reg_body, headers=headers)
        assert resp2.json()["code"] == 400

        # 审核由 provider 执行
        headers_provider = login(client, "provider_test", "pass123")
        resp3 = client.post(f"/api/v1/store-registrations/{reg_id}/review",
                            json={"result": 1, "comment": "ok"}, headers=headers_provider)
        assert resp3.json()["data"]["status"] == 1

        resp4 = client.post(f"/api/v1/store-registrations/{reg_id}/review",
                            json={"result": 1}, headers=headers_provider)
        assert resp4.json()["code"] == 400

    def test_reject_requires_comment(self, client, provider_user, db_session):
        brand = make_brand(db_session)
        db_session.commit()
        headers = login(client, "provider_test", "pass123")
        reg = StoreRegistration(user_id=provider_user.id, brand_id=brand.id,
                               store_name="s", contact_name="c", phone="1", status=0)
        db_session.add(reg)
        db_session.commit()

        resp = client.post(f"/api/v1/store-registrations/{reg.id}/review",
                          json={"result": 2}, headers=headers)
        assert resp.json()["code"] == 400


class TestTaskTemplateVersion:
    def test_published_template_cannot_be_edited(self, client, provider_user, db_session):
        brand = make_brand(db_session)
        t, v = make_template_with_version(db_session, brand.id, provider_user.id)
        db_session.commit()

        headers = login(client, "provider_test", "pass123")
        resp = client.put(f"/api/v1/task-templates/{t.id}", json={"name": "改名"}, headers=headers)
        assert resp.json()["code"] == 400

    @pytest.mark.xfail(reason="已知缺陷 P2：VersionResponse.schema_json 与 Pydantic BaseModel.schema_json() 方法冲突，导致序列化异常")
    def test_create_new_version_keeps_history(self, client, provider_user, db_session):
        brand = make_brand(db_session)
        t, v1 = make_template_with_version(db_session, brand.id, provider_user.id)
        db_session.commit()

        headers = login(client, "provider_test", "pass123")
        resp = client.post(f"/api/v1/task-templates/{t.id}/versions",
                           json={"title": "2月巡检", "description": "d2", "schema_json": '{"fields":[]}'},
                           headers=headers)
        assert resp.json()["data"]["version_number"] == 2

        resp2 = client.get(f"/api/v1/task-templates/{t.id}/versions", headers=headers)
        raw = resp2.json()["data"]
        # 容错：data 可能是 list、dict、或单个对象
        if isinstance(raw, list):
            versions = raw
        elif isinstance(raw, dict) and "items" in raw:
            versions = raw["items"]
        else:
            versions = [raw] if raw else []
        assert len(versions) == 2
        nums = set()
        for v in versions:
            if isinstance(v, dict):
                nums.add(int(v.get("version_number", 0)))
        assert nums == {1, 2}


class TestTaskPublish:
    def test_publish_by_brand_generates_assignments(self, client, provider_user, db_session):
        brand = make_brand(db_session, "发布测试品牌")
        make_store(db_session, brand.id, "门店1")
        make_store(db_session, brand.id, "门店2")
        db_session.commit()

        t, v = make_template_with_version(db_session, brand.id, provider_user.id)
        db_session.commit()

        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": v.id, "publish_type": 1}, headers=headers)
        assert resp.json()["code"] == 200
        task_id = resp.json()["data"]["id"]

        resp2 = client.get(f"/api/v1/tasks/{task_id}/assignments", headers=headers)
        assert len(resp2.json()["data"]) == 2

    def test_publish_by_specified_stores(self, client, provider_user, db_session):
        brand = make_brand(db_session, "指定门店品牌")
        s1 = make_store(db_session, brand.id, "门店A")
        s2 = make_store(db_session, brand.id, "门店B")
        s3 = make_store(db_session, brand.id, "门店C")
        db_session.commit()

        t, v = make_template_with_version(db_session, brand.id, provider_user.id)
        db_session.commit()

        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": v.id, "publish_type": 2, "store_ids": [s1.id, s3.id]},
                           headers=headers)
        task_id = resp.json()["data"]["id"]

        resp2 = client.get(f"/api/v1/tasks/{task_id}/assignments", headers=headers)
        assigned_store_ids = {a["store_id"] for a in resp2.json()["data"]}
        assert assigned_store_ids == {s1.id, s3.id}

    def test_cross_brand_store_is_rejected(self, client, provider_user, db_session):
        """跨品牌发布应被拒（当前代码未校验，预期失败）。"""
        brand_a = make_brand(db_session, "A品牌")
        brand_b = make_brand(db_session, "B品牌")
        store_in_b = make_store(db_session, brand_b.id, "B的门店")
        db_session.commit()

        t, v = make_template_with_version(db_session, brand_a.id, provider_user.id)
        db_session.commit()

        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": v.id, "publish_type": 2, "store_ids": [store_in_b.id]},
                           headers=headers)
        assert resp.json()["code"] == 400


class TestDraftSubmitReview:
    def _setup_assignment(self, db_session, roles, provider_user):
        brand = make_brand(db_session, "闭环品牌")
        store = make_store(db_session, brand.id, "闭环门店")
        store_op = make_user_with_store(db_session, roles, store.id, "op1")
        t, v = make_template_with_version(db_session, brand.id, provider_user.id)
        db_session.commit()

        task = Task(template_id=t.id, version_id=v.id, brand_id=brand.id,
                    title=v.title, publish_type=1, published_by=provider_user.id, status=1)
        db_session.add(task)
        db_session.flush()
        assignment = TaskAssignment(task_id=task.id, store_id=store.id, status=1)
        db_session.add(assignment)
        db_session.commit()
        return store_op, assignment

    def test_draft_save_and_recover(self, client, provider_user, store_user, db_session, roles):
        store_op, assignment = self._setup_assignment(db_session, roles, provider_user)
        headers = login(client, "op1", "pass123")

        resp = client.put(f"/api/v1/my-tasks/{assignment.id}/draft",
                          json={"content_json": {"n": "填了一半"}}, headers=headers)
        assert resp.json()["code"] == 200

        resp2 = client.get(f"/api/v1/my-tasks/{assignment.id}/draft", headers=headers)
        assert resp2.json()["data"]["content_json"]["n"] == "填了一半"

    def test_submit_creates_new_version_on_resubmit(self, client, provider_user, store_user, db_session, roles):
        store_op, assignment = self._setup_assignment(db_session, roles, provider_user)
        headers = login(client, "op1", "pass123")

        r1 = client.post(f"/api/v1/my-tasks/{assignment.id}/submit",
                         json={"content_json": {"n": "v1"}}, headers=headers)
        assert r1.json()["data"]["version_number"] == 1

        admin_headers = login(client, "provider_test", "pass123")
        sub_id = r1.json()["data"]["id"]
        client.post(f"/api/v1/submissions/{sub_id}/review",
                    json={"result": 2, "comment": "不合格"}, headers=admin_headers)

        r2 = client.post(f"/api/v1/my-tasks/{assignment.id}/submit",
                         json={"content_json": {"n": "v2"}}, headers=headers)
        assert r2.json()["data"]["version_number"] == 2

        r3 = client.get(f"/api/v1/my-tasks/{assignment.id}/submissions", headers=headers)
        assert len(r3.json()["data"]) == 2

    def test_review_pending_only(self, client, provider_user, store_user, db_session, roles):
        store_op, assignment = self._setup_assignment(db_session, roles, provider_user)
        headers = login(client, "op1", "pass123")
        r = client.post(f"/api/v1/my-tasks/{assignment.id}/submit",
                        json={"content_json": {"n": "x"}}, headers=headers)
        sub_id = r.json()["data"]["id"]

        admin_headers = login(client, "provider_test", "pass123")
        client.post(f"/api/v1/submissions/{sub_id}/review",
                    json={"result": 1}, headers=admin_headers)
        r2 = client.post(f"/api/v1/submissions/{sub_id}/review",
                         json={"result": 1}, headers=admin_headers)
        assert r2.json()["code"] == 400

    def test_dashboard_overview(self, client, provider_user, db_session):
        make_brand(db_session)
        db_session.commit()
        headers = login(client, "provider_test", "pass123")
        resp = client.get("/api/v1/dashboard/overview", headers=headers)
        assert resp.json()["code"] == 200
        assert "brand_total" in resp.json()["data"]
