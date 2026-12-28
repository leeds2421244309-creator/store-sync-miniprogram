"""种子脚本：初始化 3 个角色 + 1 个初始服务商账号。

用法（在 backend/ 目录下）：
    .venv\\Scripts\\python.exe -m scripts.seed
"""

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import Role, User, UserRole

INITIAL_ROLES = [
    ("provider", "服务商"),
    ("brand_admin", "品牌管理员"),
    ("store_user", "门店用户"),
]

# 初始服务商账号（开发期默认密码，上线前必须改）
INITIAL_PROVIDER = {
    "username": "admin",
    "password": "admin123",
    "name": "初始服务商管理员",
}


def seed():
    db = SessionLocal()
    try:
        # 1. 初始化角色
        role_id_map: dict[str, int] = {}
        for code, name in INITIAL_ROLES:
            role = db.query(Role).filter(Role.role_code == code).first()
            if role is None:
                role = Role(role_code=code, role_name=name)
                db.add(role)
                db.flush()
            role_id_map[code] = role.id
            print(f"  role: {code} -> id={role.id}")

        # 2. 初始服务商账号
        provider_user = db.query(User).filter(User.username == INITIAL_PROVIDER["username"]).first()
        if provider_user is None:
            provider_user = User(
                username=INITIAL_PROVIDER["username"],
                password_hash=hash_password(INITIAL_PROVIDER["password"]),
                name=INITIAL_PROVIDER["name"],
                status=1,
            )
            db.add(provider_user)
            db.flush()
            print(f"  user: {INITIAL_PROVIDER['username']} -> id={provider_user.id}")
        else:
            print(f"  user: {INITIAL_PROVIDER['username']} already exists, id={provider_user.id}")

        # 3. 绑定服务商角色
        existing = db.query(UserRole).filter(
            UserRole.user_id == provider_user.id,
            UserRole.role_id == role_id_map["provider"],
        ).first()
        if existing is None:
            db.add(UserRole(user_id=provider_user.id, role_id=role_id_map["provider"]))
            print(f"  bound user {provider_user.id} -> role provider")

        db.commit()
        print("\nSEED DONE.")
        print(f"  登录账号: {INITIAL_PROVIDER['username']} / {INITIAL_PROVIDER['password']}")
    except Exception as e:
        db.rollback()
        print(f"SEED FAILED: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
