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

# ─────────────────────────────────────────────────────────────
# 测试环境强制配置（安全加固：不继承任何外部环境变量）
# 所有 DATABASE_* 一律强制覆盖，确保测试绝不连到开发库 storesync
# ─────────────────────────────────────────────────────────────
TEST_DB_NAME = "storesync_test"
PROD_DB_NAME = "storesync"

# 强制赋值（不用 setdefault），确保外部环境变量无法污染测试配置
os.environ["DATABASE_HOST"] = "127.0.0.1"
os.environ["DATABASE_PORT"] = "3306"
os.environ["DATABASE_USER"] = "root"
os.environ["DATABASE_PASSWORD"] = os.environ.get("TEST_DB_PASSWORD", "")
os.environ["DATABASE_NAME"] = TEST_DB_NAME
os.environ["JWT_SECRET"] = "test-secret-key-for-pytest-only-32bytes"
os.environ["WECHAT_APPID"] = "test_appid"
os.environ["WECHAT_SECRET"] = "test_secret"

# ─────────────────────────────────────────────────────────────
# 安全断言：在 import app / 创建 engine 之前，强制校验最终配置
# 如果数据库名不是 storesync_test，立即终止，绝不连开发库
# ─────────────────────────────────────────────────────────────
_final_db_name = os.environ["DATABASE_NAME"]
if _final_db_name != TEST_DB_NAME:
    raise RuntimeError(
        f"[测试安全] 检测到数据库名异常：DATABASE_NAME={_final_db_name!r}。"
        f"测试环境必须强制使用 {TEST_DB_NAME!r}，"
        f"当前指向 {_final_db_name!r}，为避免误操作开发库 {PROD_DB_NAME!r}，已终止。"
    )

# 在 import app.main 之前解析最终连接参数（settings 会读这些环境变量）
_TEST_DB_HOST = os.environ["DATABASE_HOST"]
_TEST_DB_PORT = os.environ["DATABASE_PORT"]
_TEST_DB_USER = os.environ["DATABASE_USER"]
_TEST_DB_PASSWORD = os.environ["DATABASE_PASSWORD"]
_TEST_DB_NAME_FINAL = os.environ["DATABASE_NAME"]

# 二次断言：构造 URL 前再确认一次库名
assert _TEST_DB_NAME_FINAL == TEST_DB_NAME, (
    f"[测试安全] 构造连接 URL 前断言失败："
    f"最终库名={_TEST_DB_NAME_FINAL!r}，期望={TEST_DB_NAME!r}"
)

from app.main import app  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.user import Role, User, UserRole, UserRelation  # noqa: E402


# 测试库连接 URL：完全由上面强制配置拼接，不引用 settings（避免二次读取 .env）
TEST_DATABASE_URL = (
    f"mysql+pymysql://{_TEST_DB_USER}:{_TEST_DB_PASSWORD}"
    f"@{_TEST_DB_HOST}:{_TEST_DB_PORT}/{_TEST_DB_NAME_FINAL}?charset=utf8mb4"
)

# 三次断言：URL 中必须包含测试库名路径，且库名路径绝不能是开发库名
# 注意：用精确路径比较，不用子串（因为 storesync 是 storesync_test 的子串）
_url_path = TEST_DATABASE_URL.split("@")[-1].split("?")[0]  # -> /127.0.0.1:3306/storesync_test
_db_in_url = _url_path.rsplit("/", 1)[-1]  # -> storesync_test
assert _db_in_url == TEST_DB_NAME, (
    f"[测试安全] TEST_DATABASE_URL 库名不匹配：URL={TEST_DATABASE_URL}，"
    f"解析出库名={_db_in_url!r}，期望={TEST_DB_NAME!r}"
)
assert _db_in_url != PROD_DB_NAME, (
    f"[测试安全] TEST_DATABASE_URL 误指向开发库！库名={_db_in_url!r}"
)


@pytest.fixture(scope="session")
def engine():
    """会话级 engine。先建测试库（如不存在），再建表。

    安全约束：
    - root_engine 不带库名连接，仅用于 CREATE DATABASE IF NOT EXISTS storesync_test
    - 业务 engine 绑定 TEST_DATABASE_URL（已断言指向 storesync_test）
    - drop_all 只对该 engine 执行，绝不触碰开发库
    """
    # 不带库名的 root 连接（仅用于建库，不读写任何业务表）
    root_url = (
        f"mysql+pymysql://{_TEST_DB_USER}:{_TEST_DB_PASSWORD}"
        f"@{_TEST_DB_HOST}:{_TEST_DB_PORT}/?charset=utf8mb4"
    )
    root_engine = create_engine(root_url, isolation_level="AUTOCOMMIT")
    with root_engine.connect() as conn:
        conn.execute(text(
            f"CREATE DATABASE IF NOT EXISTS {TEST_DB_NAME} "
            "DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci"
        ))
    root_engine.dispose()

    # 业务 engine：绑定测试库 URL（构造时已三次断言）
    engine = create_engine(TEST_DATABASE_URL)

    # 四次断言：engine.url 的库名必须精确等于测试库名
    # （用路径解析精确比较，不用子串，避免 storesync 是 storesync_test 子串误报）
    engine_url_str = str(engine.url)
    _engine_db = engine_url_str.split("@")[-1].split("?")[0].rsplit("/", 1)[-1]
    assert _engine_db == TEST_DB_NAME, (
        f"[测试安全] engine.url 库名不匹配：{engine_url_str}，"
        f"解析出库名={_engine_db!r}，期望={TEST_DB_NAME!r}"
    )
    assert _engine_db != PROD_DB_NAME, (
        f"[测试安全] engine.url 误指向开发库！库名={_engine_db!r}"
    )

    Base.metadata.create_all(engine)
    yield engine

    # drop_all 安全条件：仅当 engine.url 库名精确等于测试库时才执行
    if _engine_db == TEST_DB_NAME:
        Base.metadata.drop_all(engine)
    else:
        # 兜底：库名异常，绝不 drop，只告警
        import warnings
        warnings.warn(
            f"[测试安全] drop_all 被跳过：engine.url={engine_url_str} 库名={_engine_db!r} 不在白名单",
            RuntimeWarning,
        )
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
    """R1：brand_admin 必须有 UserRelation 关联一个品牌才能访问品牌数据。"""
    user = _make_user(db_session, roles, "brand_admin_test", "pass123", "brand_admin", name="测试品牌管理员")
    # 创建一个品牌并关联给该 brand_admin
    from app.models.org import Brand
    brand = Brand(brand_name="品牌管理员所属品牌", status=1)
    db_session.add(brand)
    db_session.flush()
    db_session.add(UserRelation(
        user_id=user.id, brand_id=brand.id, relation_type="brand_admin"
    ))
    db_session.commit()
    user._brand_id = brand.id  # 方便测试用例引用
    return user


@pytest.fixture(scope="function")
def store_user(db_session, roles):
    return _make_user(db_session, roles, "store_user_test", "pass123", "store_user", openid="test_openid_1", name="测试门店用户")


def login(client, username, password):
    resp = client.post("/api/v1/auth/web-login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
