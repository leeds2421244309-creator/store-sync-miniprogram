"""R10-B 生产环境配置强制校验测试。

测试策略：
- 直接构造 Settings 实例，通过关键字参数覆盖字段，不读取真实 .env。
- 验证生产环境各种非法配置确实抛 pydantic ValidationError。
- 验证开发环境保持宽松，不阻断。
- 验证错误信息不含真实密钥值。
"""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


# 一个满足生产安全要求的"合法"配置（不含真实密钥，仅用于测试）
_VALID_PROD_SECRET = "a" * 48  # 48 字符随机串（满足 >=32 要求）


def _make_prod_settings(**overrides) -> Settings:
    """构造一个生产环境 Settings，默认合法，允许调用方覆盖任意字段。"""
    base = dict(
        APP_ENV="production",
        DEBUG=False,
        JWT_SECRET=_VALID_PROD_SECRET,
    )
    base.update(overrides)
    return Settings(**base)


class TestProductionRejects:
    """生产环境必须拒绝的非法配置。"""

    def test_prod_rejects_debug_true(self):
        """生产环境 DEBUG=True 必须启动失败。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(DEBUG=True)
        msg = str(exc_info.value)
        assert "DEBUG" in msg or "DEBUG=False" in msg, f"错误信息应提示 DEBUG: {msg}"

    def test_prod_rejects_placeholder_jwt_secret_dev_default(self):
        """生产环境使用开发默认密钥必须失败。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(JWT_SECRET="dev-secret-change-in-production")
        msg = str(exc_info.value)
        assert "JWT_SECRET" in msg or "占位符" in msg, f"应提示 JWT_SECRET 占位符: {msg}"

    def test_prod_rejects_placeholder_jwt_secret_example(self):
        """生产环境使用 .env.example 占位符必须失败。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(JWT_SECRET="change-me-to-a-random-long-secret")
        assert "JWT_SECRET" in str(exc_info.value)

    def test_prod_rejects_empty_jwt_secret(self):
        """生产环境 JWT_SECRET 为空必须失败。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(JWT_SECRET="")
        assert "JWT_SECRET" in str(exc_info.value)

    def test_prod_rejects_short_jwt_secret(self):
        """生产环境 JWT_SECRET 长度 < 32 必须失败。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(JWT_SECRET="short-secret-123")  # 15 字符
        msg = str(exc_info.value)
        assert "长度" in msg or "不足" in msg, f"应提示长度不足: {msg}"

    def test_prod_rejects_debug_and_placeholder_together(self):
        """多个非法项同时存在时，错误信息应包含全部问题。"""
        with pytest.raises(ValidationError) as exc_info:
            _make_prod_settings(
                DEBUG=True,
                JWT_SECRET="dev-secret-change-in-production",
            )
        msg = str(exc_info.value)
        # 两者都应被报告
        assert "DEBUG" in msg, f"应同时报告 DEBUG 问题: {msg}"
        assert "JWT_SECRET" in msg, f"应同时报告 JWT_SECRET 问题: {msg}"


class TestProductionAccepts:
    """生产环境合法配置可以正常启动。"""

    def test_prod_accepts_valid_config(self):
        """DEBUG=False + 强随机 JWT_SECRET → 正常构造。"""
        s = _make_prod_settings()
        assert s.APP_ENV == "production"
        assert s.DEBUG is False
        assert len(s.JWT_SECRET) >= 32

    def test_prod_accepts_exactly_32_char_secret(self):
        """JWT_SECRET 恰好 32 字符 → 通过边界。"""
        s = _make_prod_settings(JWT_SECRET="b" * 32)
        assert s.DEBUG is False


class TestDevelopmentRelaxed:
    """开发环境保持宽松，不阻断。"""

    def test_dev_allows_debug_true(self):
        """开发环境 DEBUG=True 是默认行为，不报错。"""
        s = Settings(APP_ENV="development", DEBUG=True)
        assert s.DEBUG is True

    def test_dev_allows_default_jwt_secret(self):
        """开发环境使用默认 JWT_SECRET 不报错（本地开发便利）。

        注意：显式传参避免被 .env 真实值干扰。
        """
        s = Settings(APP_ENV="development", JWT_SECRET="dev-secret-change-in-production")
        assert s.JWT_SECRET == "dev-secret-change-in-production"

    def test_dev_allows_empty_jwt_secret(self):
        """开发环境空 JWT_SECRET 也不报错（仅本地跑通）。"""
        s = Settings(APP_ENV="development", JWT_SECRET="")
        assert s.JWT_SECRET == ""


class TestErrorMessageSafety:
    """错误信息不得泄露真实密钥。"""

    def test_error_message_does_not_leak_secret_value(self):
        """校验失败的错误信息不得包含用户传入的密钥原值。"""
        secret = "my-super-secret-key-that-should-not-appear-123456"
        with pytest.raises(ValidationError) as exc_info:
            # 用这个密钥 + DEBUG=True 触发失败
            Settings(APP_ENV="production", DEBUG=True, JWT_SECRET=secret)
        msg = str(exc_info.value)
        assert secret not in msg, f"错误信息泄露了密钥原值: {msg}"
        # 但应该提到字段名
        assert "JWT_SECRET" in msg or "DEBUG" in msg
