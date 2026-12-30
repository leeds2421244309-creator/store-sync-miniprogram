"""门店级数据隔离测试（第四阶段第一批：R2 IDOR 修复验证）。

场景：同一品牌下两个门店 Store A1 / Store A2，各自独立用户。
验证：门店用户只能操作属于自己门店的 assignment，不能通过篡改
assignment_id 读取/覆盖其他门店的草稿或提交历史。

注意：被拒绝的写操作必须回库断言 Store A2 的数据未发生任何变化。
"""

import pytest
from sqlalchemy import select

from tests.helpers import login, make_brand, make_store, make_user_with_store, make_template_with_version
from app.models.submission import Submission, SubmissionDraft
from app.models.task import Task, TaskAssignment
from app.models.org import Store


@pytest.fixture(scope="function")
def two_stores_setup(client, db_session, roles, provider_user):
    """搭建双门店闭环环境。

    返回 dict：
    - store_a1 / store_a2：两个门店
    - user_a1 / user_a2：两个门店用户
    - asg_a1 / asg_a2：两条独立任务分配
    - draft_a2：Store A2 已保存的草稿（越权写攻击的靶子）
    """
    brand = make_brand(db_session, "隔离测试品牌")
    store_a1 = make_store(db_session, brand.id, "门店A1")
    store_a2 = make_store(db_session, brand.id, "门店A2")
    db_session.flush()

    user_a1 = make_user_with_store(db_session, roles, store_a1.id, "op_a1")
    user_a2 = make_user_with_store(db_session, roles, store_a2.id, "op_a2")

    t, v = make_template_with_version(db_session, brand.id, provider_user.id)
    db_session.flush()

    task = Task(
        template_id=t.id, version_id=v.id, brand_id=brand.id,
        title=v.title, publish_type=1, published_by=provider_user.id, status=1,
    )
    db_session.add(task)
    db_session.flush()

    asg_a1 = TaskAssignment(task_id=task.id, store_id=store_a1.id, status=1)
    asg_a2 = TaskAssignment(task_id=task.id, store_id=store_a2.id, status=1)
    db_session.add_all([asg_a1, asg_a2])
    db_session.flush()

    # Store A2 预置草稿与提交记录，作为越权攻击的靶子
    draft_a2 = SubmissionDraft(assignment_id=asg_a2.id, content_json={"secret": "A2私有内容"})
    db_session.add(draft_a2)
    sub_a2 = Submission(
        assignment_id=asg_a2.id, version_number=1, version_id=v.id,
        content_json={"private": "A2提交数据"}, status=1, submitted_by=user_a2.id,
    )
    db_session.add(sub_a2)
    db_session.commit()

    return {
        "store_a1": store_a1,
        "store_a2": store_a2,
        "user_a1": user_a1,
        "user_a2": user_a2,
        "asg_a1": asg_a1,
        "asg_a2": asg_a2,
        "draft_a2": draft_a2,
        "sub_a2": sub_a2,
        "version": v,
    }


class TestDraftIsolation:
    def test_a1_reads_own_draft_success(self, client, two_stores_setup):
        """基线：User A1 读自己门店草稿应成功（自己尚无草稿，返回 null）。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")
        resp = client.get(f"/api/v1/my-tasks/{s['asg_a1'].id}/draft", headers=headers)
        assert resp.json()["code"] == 200
        assert resp.json()["data"]["content_json"] is None

    def test_a1_cannot_read_a2_draft(self, client, two_stores_setup):
        """R2：User A1 读 Store A2 草稿必须被拒绝（404 隐藏资源存在性）。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")
        resp = client.get(f"/api/v1/my-tasks/{s['asg_a2'].id}/draft", headers=headers)
        assert resp.json()["code"] == 404, resp.text
        assert "secret" not in resp.text

    def test_a1_cannot_overwrite_a2_draft(self, client, two_stores_setup, db_session):
        """R2：User A1 覆盖 Store A2 草稿必须被拒绝，且 A2 数据零变化。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")

        resp = client.put(
            f"/api/v1/my-tasks/{s['asg_a2'].id}/draft",
            json={"content_json": {"hack": "越权写入"}},
            headers=headers,
        )
        assert resp.json()["code"] == 404, resp.text

        # 回库断言 A2 草稿内容、assignment 状态均未变化
        db_session.expire_all()
        draft = db_session.get(SubmissionDraft, s["draft_a2"].id)
        assert draft.content_json == {"secret": "A2私有内容"}
        asg2 = db_session.get(TaskAssignment, s["asg_a2"].id)
        assert asg2.status == 1, "A2 assignment.status 被越权篡改"


class TestSubmissionIsolation:
    def test_a1_reads_own_submissions_success(self, client, two_stores_setup):
        """基线：User A1 读自己门店提交历史应成功（自己无提交，空列表）。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")
        resp = client.get(f"/api/v1/my-tasks/{s['asg_a1'].id}/submissions", headers=headers)
        assert resp.json()["code"] == 200
        assert resp.json()["data"] == []

    def test_a1_cannot_read_a2_submissions(self, client, two_stores_setup):
        """R2：User A1 读 Store A2 提交历史必须被拒绝（不能泄露 A2 提交内容）。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")
        resp = client.get(f"/api/v1/my-tasks/{s['asg_a2'].id}/submissions", headers=headers)
        assert resp.json()["code"] == 404, resp.text
        assert "private" not in resp.text

    def test_a1_cannot_submit_for_a2(self, client, two_stores_setup, db_session):
        """R2：User A1 冒用 Store A2 身份提交必须被拒绝，且 A2 提交记录零增长。"""
        s = two_stores_setup
        headers = login(client, "op_a1", "pass123")

        resp = client.post(
            f"/api/v1/my-tasks/{s['asg_a2'].id}/submit",
            json={"content_json": {"hack": "越权提交"}},
            headers=headers,
        )
        assert resp.json()["code"] == 404, resp.text

        # 回库断言：A2 提交数量仍为 1，状态仍为待审核
        db_session.expire_all()
        subs = db_session.execute(
            select(Submission).where(Submission.assignment_id == s["asg_a2"].id, Submission.is_deleted == 0)
        ).scalars().all()
        assert len(subs) == 1, "越权提交成功，A2 产生了新提交记录"
        assert subs[0].status == 1
        asg2 = db_session.get(TaskAssignment, s["asg_a2"].id)
        assert asg2.status == 1


def _count_assignments_for(db, task_id):
    return db.execute(
        select(TaskAssignment).where(TaskAssignment.task_id == task_id, TaskAssignment.is_deleted == 0)
    ).scalars().all()


class TestCrossBrandPublish:
    """R3：publish_type=2 指定门店发布必须校验门店品牌归属。"""

    @pytest.fixture(scope="function")
    def two_brands_setup(self, db_session, provider_user):
        brand_a = make_brand(db_session, "发布品牌A")
        brand_b = make_brand(db_session, "发布品牌B")
        store_a1 = make_store(db_session, brand_a.id, "A门店1")
        store_a2 = make_store(db_session, brand_a.id, "A门店2")
        store_b1 = make_store(db_session, brand_b.id, "B门店1")
        db_session.flush()
        t_a, v_a = make_template_with_version(db_session, brand_a.id, provider_user.id)
        db_session.commit()
        return {
            "brand_a": brand_a, "brand_b": brand_b,
            "store_a1": store_a1, "store_a2": store_a2, "store_b1": store_b1,
            "t_a": t_a, "v_a": v_a,
        }

    def test_publish_to_same_brand_store_success(self, client, two_brands_setup):
        """场景1：品牌A任务发布给品牌A门店 → 成功。"""
        s = two_brands_setup
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 2,
                                 "store_ids": [s["store_a1"].id, s["store_a2"].id]},
                           headers=headers)
        assert resp.json()["code"] == 200, resp.text
        task_id = resp.json()["data"]["id"]
        resp2 = client.get(f"/api/v1/tasks/{task_id}/assignments", headers=headers)
        assert {a["store_id"] for a in resp2.json()["data"]} == {s["store_a1"].id, s["store_a2"].id}

    def test_publish_to_other_brand_store_rejected(self, client, two_brands_setup, db_session):
        """场景2：品牌A任务发布给品牌B门店 → 拒绝，且不产生任何分配。"""
        s = two_brands_setup
        headers = login(client, "provider_test", "pass123")
        before_ids = {t.id for t in db_session.execute(select(Task)).scalars().all()}
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 2,
                                 "store_ids": [s["store_b1"].id]},
                           headers=headers)
        assert resp.json()["code"] == 400, resp.text
        # 回库：没有新增 Task、没有跨品牌分配
        after = db_session.execute(select(Task)).scalars().all()
        assert {t.id for t in after} == before_ids, "失败请求产生了 Task"

    def test_mixed_brand_stores_rejected_atomically(self, client, two_brands_setup, db_session):
        """场景3：同时指定 A、B 门店 → 整单拒绝，不允许部分成功（A门店也不能被分配）。"""
        s = two_brands_setup
        headers = login(client, "provider_test", "pass123")
        before_ids = {t.id for t in db_session.execute(select(Task)).scalars().all()}
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 2,
                                 "store_ids": [s["store_a1"].id, s["store_b1"].id]},
                           headers=headers)
        assert resp.json()["code"] == 400, resp.text
        after = db_session.execute(select(Task)).scalars().all()
        assert {t.id for t in after} == before_ids, "混合品牌请求产生了 Task（部分成功）"

    def test_publish_to_nonexistent_store_rejected(self, client, two_brands_setup, db_session):
        """场景4：指定不存在的门店 → 拒绝。"""
        s = two_brands_setup
        headers = login(client, "provider_test", "pass123")
        fake_id = 999999
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 2,
                                 "store_ids": [fake_id]},
                           headers=headers)
        assert resp.json()["code"] == 400, resp.text

    def test_publish_to_soft_deleted_store_rejected(self, client, two_brands_setup, db_session):
        """场景5：指定已软删除门店 → 拒绝。"""
        s = two_brands_setup
        s["store_a1"].is_deleted = 1
        db_session.commit()
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 2,
                                 "store_ids": [s["store_a1"].id]},
                           headers=headers)
        assert resp.json()["code"] == 400, resp.text

    def test_publish_by_brand_unchanged(self, client, two_brands_setup):
        """场景6：按品牌发布（publish_type=1）原有行为不受影响。"""
        s = two_brands_setup
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/tasks/publish",
                           json={"version_id": s["v_a"].id, "publish_type": 1},
                           headers=headers)
        assert resp.json()["code"] == 200, resp.text
        task_id = resp.json()["data"]["id"]
        resp2 = client.get(f"/api/v1/tasks/{task_id}/assignments", headers=headers)
        store_ids = {a["store_id"] for a in resp2.json()["data"]}
        assert store_ids == {s["store_a1"].id, s["store_a2"].id}
        assert s["store_b1"].id not in store_ids


class TestReviewStateMachine:
    """R4：审核状态机。Submission.status: 1待审核 2通过 3退回。"""

    def _make_pending_submission(self, db_session, roles, provider_user):
        brand = make_brand(db_session, "审核品牌")
        store = make_store(db_session, brand.id, "审核门店")
        store_op = make_user_with_store(db_session, roles, store.id, "review_op")
        t, v = make_template_with_version(db_session, brand.id, provider_user.id)
        task = Task(template_id=t.id, version_id=v.id, brand_id=brand.id,
                    title=v.title, publish_type=1, published_by=provider_user.id, status=1)
        db_session.add(task)
        db_session.flush()
        assignment = TaskAssignment(task_id=task.id, store_id=store.id, status=3)
        db_session.add(assignment)
        db_session.flush()
        sub = Submission(assignment_id=assignment.id, version_number=1, version_id=v.id,
                         content_json={"x": "1"}, status=1, submitted_by=store_op.id)
        db_session.add(sub)
        db_session.commit()
        return sub, assignment

    def test_approve_sets_submission_2_assignment_5(self, client, db_session, roles, provider_user):
        """待审核 → 通过：Submission=2，Assignment=5。"""
        sub, assignment = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "provider_test", "pass123")
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 1}, headers=headers)
        assert resp.json()["code"] == 200, resp.text
        db_session.expire_all()
        assert db_session.get(Submission, sub.id).status == 2
        assert db_session.get(TaskAssignment, assignment.id).status == 5

    def test_reject_sets_submission_3_assignment_4(self, client, db_session, roles, provider_user):
        """待审核 → 退回：Submission=3，Assignment=4。"""
        sub, assignment = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "provider_test", "pass123")
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 2, "comment": "不合格"}, headers=headers)
        assert resp.json()["code"] == 200, resp.text
        db_session.expire_all()
        assert db_session.get(Submission, sub.id).status == 3
        assert db_session.get(TaskAssignment, assignment.id).status == 4

    def test_approve_twice_rejected(self, client, db_session, roles, provider_user):
        """已通过记录重复审核：拒绝，且状态/审核意见不变。"""
        sub, assignment = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "provider_test", "pass123")
        client.post(f"/api/v1/submissions/{sub.id}/review", json={"result": 1}, headers=headers)
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 2, "comment": "想改成退回"}, headers=headers)
        assert resp.json()["code"] == 400, resp.text
        db_session.expire_all()
        assert db_session.get(Submission, sub.id).status == 2, "已通过记录被二次审核篡改"
        assert db_session.get(TaskAssignment, assignment.id).status == 5

    def test_reject_twice_rejected(self, client, db_session, roles, provider_user):
        """已退回记录重复审核：拒绝。"""
        sub, assignment = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "provider_test", "pass123")
        client.post(f"/api/v1/submissions/{sub.id}/review",
                    json={"result": 2, "comment": "c1"}, headers=headers)
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 1}, headers=headers)
        assert resp.json()["code"] == 400, resp.text
        db_session.expire_all()
        assert db_session.get(Submission, sub.id).status == 3
        assert db_session.get(TaskAssignment, assignment.id).status == 4

    def test_soft_deleted_submission_rejected(self, client, db_session, roles, provider_user):
        """已软删除提交：审核拒绝。"""
        sub, _ = self._make_pending_submission(db_session, roles, provider_user)
        sub.is_deleted = 1
        db_session.commit()
        headers = login(client, "provider_test", "pass123")
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 1}, headers=headers)
        assert resp.json()["code"] == 400, resp.text

    def test_nonexistent_submission_rejected(self, client, db_session, provider_user):
        """不存在的提交：审核拒绝。"""
        headers = login(client, "provider_test", "pass123")
        resp = client.post("/api/v1/submissions/999999/review",
                           json={"result": 1}, headers=headers)
        assert resp.json()["code"] == 400, resp.text

    def test_non_provider_review_rejected(self, client, db_session, roles, brand_admin_user, provider_user):
        """非服务商（brand_admin）审核：403 拒绝。"""
        sub, _ = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "brand_admin_test", "pass123")
        resp = client.post(f"/api/v1/submissions/{sub.id}/review",
                           json={"result": 1}, headers=headers)
        assert resp.json()["code"] == 403, resp.text
        db_session.expire_all()
        assert db_session.get(Submission, sub.id).status == 1

    def test_dashboard_pending_counts_only_status_1(self, client, db_session, roles, provider_user):
        """Dashboard 待审核数量只统计 status=1（通过/退回后应减出）。"""
        sub, assignment = self._make_pending_submission(db_session, roles, provider_user)
        headers = login(client, "provider_test", "pass123")
        before = client.get("/api/v1/dashboard/overview", headers=headers).json()["data"]["pending_submissions"]
        client.post(f"/api/v1/submissions/{sub.id}/review", json={"result": 1}, headers=headers)
        after = client.get("/api/v1/dashboard/overview", headers=headers).json()["data"]["pending_submissions"]
        assert after == before - 1
