"""pytest 全局配置：测试客户端、测试数据库会话、测试账号 fixtures。

设计原则：
- 不依赖开发库 storesync，使用独立的 storesync_test 库。
- 每个测试函数用事务回滚隔离，避免污染。
- 测试前自动建表，测试后清空。
"""

import os
import sys
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.security import HTTPBearer
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 让 pytest 能 import app
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# 测试库配置（与开发库分开）
os.environ.setdefault("DATABASE_HOST", "127.0.0.1")
os.environ.setdefault("DATABASE_PORT", "3306")
os.environ.setdefault("DATABASE_USER", "root")
os.environ.setdefault("DATABASE_PASSWORD", os.environ.get("TEST_DB_PASSWORD", ""))
os.environ.setdefault("DATABASE_NAME", "storesync_test")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-32bytes")
os.environ.setdefault("WECHAT_APPID", "test_appid")
os.environ.setdefault("WECHAT_SECRET", "test_secret")

from app.main import app  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import Role, User, UserRole, UserRelation  # noqa: E402


TEST_DATABASE_URL = (
    f"mysql+pymysql://{os.environ['DATABASE_USER']}:{os.environ['DATABASE_PASSWORD']}"
    f"@{os.environ['DATABASE_HOST']}:{os.environ['DATABASE_PORT']}/{os.environ['DATABASE_NAME']}?charset=utf8mb4"
)


@pytest.fixture(scope="session")
def engine():
    """会话级 engine。先建测试库（如不存在），再建表。"""
    # 连接不带库名的 root，确保测试库存在
    root_url = (
        f"mysql+pymysql://{os.environ['DATABASE_USER']}:{os.environ['DATABASE_PASSWORD']}"
        f"@{os.environ['DATABASE_HOST']}:{os.environ['DATABASE_PORT']}/?charset=utf8mb4"
    )
    root_engine = create_engine(root_url, isolation_level="AUTOCOMMIT")
    with root_engine.connect() as conn:
        conn.execute(text(
            "CREATE DATABASE IF NOT EXISTS storesync_test "
            "DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci"
        ))
    root_engine.dispose()

    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(engine):
    """函数级事务会话：每个测试开始前开事务，结束后回滚。"""
    connection = engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(db_session):
    """测试客户端：覆盖 get_db + get_current_user，用同一事务会话。

    说明：生产代码 get_current_user 内部用 SessionLocal() 而非 get_db 注入，
    这是 P0 设计缺陷（见测试报告）。测试中用 monkeypatch 让它走 db_session，
    不改业务代码。
    """

    def _get_test_db():
        yield db_session

    async def _fake_get_current_user(
        credentials=Depends(HTTPBearer(auto_error=False)),
    ):
        from app.core.security import decode_access_token, UnauthorizedError
        from app.models.user import User as UserModel
        if credentials is None or not credentials.credentials:
            raise UnauthorizedError()
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", 0))
        if user_id <= 0:
            raise UnauthorizedError()
        user = db_session.get(UserModel, user_id)
        if user is None or user.is_deleted == 1:
            raise UnauthorizedError("账号不存在或已注销")
        if user.status != 1:
            raise UnauthorizedError("账号已被禁用")
        user._roles = payload.get("roles", [])
        return user

    app.dependency_overrides[get_db] = _get_test_db
    # 关键：用 dependency_overrides 覆盖 get_current_user
    # （不能直接改模块属性，FastAPI 在导入时已绑定原函数引用）
    from app.core.security import get_current_user as original_get_current_user
    app.dependency_overrides[original_get_current_user] = _fake_get_current_user

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── 测试账号 fixtures ──

@pytest.fixture(scope="function")
def roles(db_session):
    """初始化 3 个角色。"""
    data = [
        ("provider", "服务商"),
        ("brand_admin", "品牌管理员"),
        ("store_user", "门店用户"),
    ]
    role_map = {}
    for code, name in data:
        r = Role(role_code=code, role_name=name)
        db_session.add(r)
        db_session.flush()
        role_map[code] = r.id
    db_session.commit()
    return role_map


def _make_user(db_session, roles, username, password, role_code, **kwargs):
    user = User(
        username=username,
        password_hash=hash_password(password),
        status=1,
        **kwargs,
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(UserRole(user_id=user.id, role_id=roles[role_code]))
    db_session.commit()
    return user


@pytest.fixture(scope="function")
def provider_user(db_session, roles):
    return _make_user(db_session, roles, "provider_test", "pass123", "provider", name="测试服务商")


@pytest.fixture(scope="function")
def brand_admin_user(db_session, roles):
    return _make_user(db_session, roles, "brand_admin_test", "pass123", "brand_admin", name="测试品牌管理员")


@pytest.fixture(scope="function")
def store_user(db_session, roles):
    return _make_user(db_session, roles, "store_user_test", "pass123", "store_user", openid="test_openid_1", name="测试门店用户")


def login(client, username, password):
    resp = client.post("/api/v1/auth/web-login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
