USE storesync;
-- 查看现有角色
SELECT id, role_code FROM roles;
-- 预期：provider / brand_admin / store_user 各一条

-- 创建品牌管理员账号
INSERT INTO users (username, password_hash, status, is_deleted)
VALUES ('brand_admin_test', '$2b$12$...', 1, 0);
-- 密码哈希：用 .venv\Scripts\python.exe -c "from app.core.security import hash_password; print(hash_password('pass123'))"

-- 关联 brand_admin 角色
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r
WHERE u.username = 'brand_admin_test' AND r.role_code = 'brand_admin';

-- 创建门店用户账号
INSERT INTO users (username, password_hash, status, is_deleted)
VALUES ('store_user_test', '$2b$12$...', 1, 0);

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r
WHERE u.username = 'store_user_test' AND r.role_code = 'store_user';