"""门店任务中心、草稿、提交、审核业务逻辑。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.submission import Review, Submission, SubmissionDraft
from app.models.task import Task, TaskAssignment, TaskTemplateVersion
from app.models.user import UserRelation


def _get_my_store_id(db: Session, user_id: int) -> int:
    """通过 user_relations 查当前用户所属门店。"""
    rel = db.execute(
        select(UserRelation)
        .where(UserRelation.user_id == user_id, UserRelation.store_id.isnot(None), UserRelation.is_deleted == 0)
        .order_by(UserRelation.id.desc())
    ).scalars().first()
    if rel is None or rel.store_id is None:
        raise BadRequestError("当前账号未关联门店，请先完成注册审核")
    return rel.store_id


def _get_my_assignment(db: Session, assignment_id: int, user_id: int) -> TaskAssignment:
    """按 assignment_id 取当前用户所属门店的任务分配。

    归属校验（R2 修复）：
    - 分配不存在 / 已删除 / 不属于当前用户门店 → 404，隐藏资源存在性。
    任何调用方拿到本函数返回值后，才能操作对应草稿/提交。
    """
    store_id = _get_my_store_id(db, user_id)
    assignment = db.get(TaskAssignment, assignment_id)
    if assignment is None or assignment.is_deleted == 1 or assignment.store_id != store_id:
        raise NotFoundError("任务分配不存在")
    return assignment


def list_my_tasks(db: Session, user_id: int, status: Optional[int] = None) -> list[dict]:
    """门店用户查看自己的任务列表（含表单 schema）。"""
    store_id = _get_my_store_id(db, user_id)
    stmt = (
        select(TaskAssignment, Task, TaskTemplateVersion)
        .join(Task, Task.id == TaskAssignment.task_id)
        .join(TaskTemplateVersion, TaskTemplateVersion.id == Task.version_id)
        .where(TaskAssignment.store_id == store_id, TaskAssignment.is_deleted == 0)
    )
    if status is not None:
        stmt = stmt.where(TaskAssignment.status == status)
    rows = db.execute(stmt.order_by(TaskAssignment.id.desc())).all()
    result = []
    for assignment, task, version in rows:
        result.append({
            "assignment_id": assignment.id,
            "task_id": task.id,
            "title": task.title,
            "description": task.description,
            "deadline": task.deadline,
            "status": assignment.status,
            "assigned_at": assignment.assigned_at,
            "submitted_at": assignment.submitted_at,
            "completed_at": assignment.completed_at,
            "schema_json": version.schema_json,
        })
    return result


def get_draft(db: Session, assignment_id: int, user_id: int) -> Optional[dict]:
    """获取草稿内容。"""
    _get_my_assignment(db, assignment_id, user_id)
    draft = db.execute(
        select(SubmissionDraft).where(
            SubmissionDraft.assignment_id == assignment_id, SubmissionDraft.is_deleted == 0
        )
    ).scalar_one_or_none()
    if draft is None:
        return None
    return {"content_json": draft.content_json}


def save_draft(db: Session, assignment_id: int, user_id: int, content_json: dict) -> SubmissionDraft:
    """保存/更新草稿（upsert）。"""
    assignment = _get_my_assignment(db, assignment_id, user_id)
    draft = db.execute(
        select(SubmissionDraft).where(
            SubmissionDraft.assignment_id == assignment_id, SubmissionDraft.is_deleted == 0
        )
    ).scalar_one_or_none()
    if draft is None:
        draft = SubmissionDraft(assignment_id=assignment_id, content_json=content_json)
        db.add(draft)
    else:
        draft.content_json = content_json

    # 任务分配状态：草稿中（2）
    if assignment.status == 1:
        assignment.status = 2

    db.commit()
    db.refresh(draft)
    return draft


def submit_task(db: Session, assignment_id: int, user_id: int, content_json: dict) -> Submission:
    """正式提交任务（Q7：生成新版本提交，保留历史）。"""
    assignment = _get_my_assignment(db, assignment_id, user_id)

    task = db.get(Task, assignment.task_id)
    if task is None:
        raise NotFoundError("任务不存在")

    # 计算提交版本号
    max_ver = db.execute(
        select(func.max(Submission.version_number)).where(Submission.assignment_id == assignment_id)
    ).scalar()
    next_ver = (max_ver or 0) + 1

    submission = Submission(
        assignment_id=assignment_id,
        version_number=next_ver,
        version_id=task.version_id,
        content_json=content_json,
        status=1,  # 待审核
        submitted_by=user_id,
    )
    db.add(submission)

    # 更新分配状态：待审核（3），记录提交时间
    assignment.status = 3
    assignment.submitted_at = datetime.utcnow()

    db.commit()
    db.refresh(submission)
    return submission


def list_submissions(db: Session, assignment_id: int, user_id: int) -> list[Submission]:
    """我的提交历史。归属校验在 Service 层完成（R2 修复）。"""
    _get_my_assignment(db, assignment_id, user_id)
    return db.execute(
        select(Submission)
        .where(Submission.assignment_id == assignment_id, Submission.is_deleted == 0)
        .order_by(Submission.version_number.desc())
    ).scalars().all()


def review_submission(db: Session, submission_id: int, reviewer_id: int, result: int, comment: Optional[str]) -> Review:
    """审核提交。result: 1=通过 2=退回。

    R4 修复：
    1. 独立校验：存在、未软删除、待审核（status==1），缺一即拒。
    2. 状态映射：result≠status，禁止直接赋值。
       - result=1通过 → Submission.status=2，Assignment.status=5（已完成）
       - result=2退回 → Submission.status=3，Assignment.status=4（待修改）
    3. 所有校验在 db.commit() 之前完成，失败时无任何写入。
    """
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise BadRequestError("提交记录不存在")
    if submission.is_deleted == 1:
        raise BadRequestError("提交记录已删除，无法审核")
    if submission.status != 1:
        raise BadRequestError("该提交不在待审核状态，请勿重复审核")
    if result == 2 and not comment:
        raise BadRequestError("退回时必须填写原因")

    # 更新提交状态（result 与 status 是两套编码）
    submission.status = 2 if result == 1 else 3

    # 创建审核记录
    review = Review(
        submission_id=submission_id,
        result=result,
        comment=comment,
        reviewer_id=reviewer_id,
    )
    db.add(review)

    # 更新分配状态
    assignment = db.get(TaskAssignment, submission.assignment_id)
    if result == 1:
        assignment.status = 5  # 已完成
        assignment.completed_at = datetime.utcnow()
    else:
        assignment.status = 4  # 待修改

    db.commit()
    db.refresh(review)
    return review
