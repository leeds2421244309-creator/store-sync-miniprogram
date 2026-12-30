"""测试辅助工具：登录、工厂函数等。"""

from app.core.security import hash_password


def login(client, username, password):
    """用账号密码登录，返回带 token 的 header dict。"""
    resp = client.post("/api/v1/auth/web-login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_brand(db, name="品牌A"):
    from app.models.org import Brand
    b = Brand(brand_name=name, status=1)
    db.add(b)
    db.flush()
    return b


def make_store(db, brand_id, name="门店001"):
    from app.models.org import Store
    s = Store(brand_id=brand_id, store_name=name, contact_name="张三", phone="13800000000", status=1)
    db.add(s)
    db.flush()
    return s


def make_user_with_store(db, roles, store_id, username="store_op"):
    from app.models.user import User, UserRole, UserRelation
    u = User(username=username, password_hash=hash_password("pass123"), status=1)
    db.add(u)
    db.flush()
    db.add(UserRole(user_id=u.id, role_id=roles["store_user"]))
    db.add(UserRelation(user_id=u.id, store_id=store_id, relation_type="store_manager"))
    db.flush()
    return u


SCHEMA = '{"fields":[{"field_key":"n","field_label":"名称","field_type":"text","required":true}]}'


def make_template_with_version(db, brand_id, created_by):
    from app.models.task import TaskTemplate, TaskTemplateVersion
    t = TaskTemplate(brand_id=brand_id, name="巡检模板", status=1, created_by=created_by)
    db.add(t)
    db.flush()
    v = TaskTemplateVersion(
        template_id=t.id, version_number=1, title="1月巡检", description="desc",
        schema_json=SCHEMA, created_by=created_by,
    )
    db.add(v)
    t.status = 2
    db.flush()
    return t, v
