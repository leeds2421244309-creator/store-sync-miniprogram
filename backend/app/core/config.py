
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 已知不安全的 JWT_SECRET 占位符（开发默认值 + .env.example 占位符）。
# 生产环境若仍使用这些值，启动必须失败。
# 注意：这些常量本身不含真实密钥，只是用于识别"未配置"状态。
_PLACEHOLDER_JWT_SECRETS = frozenset({
    "",
    "dev-secret-change-in-production",
    "change-me-to-a-random-long-secret",
})

# 生产环境 JWT_SECRET 最小长度（RFC 7518 推荐 HS256 密钥至少 32 字节）
_MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    APP_NAME: str = "StoreSync API"
    # 环境标识：development / production。开发环境宽松，生产环境强制安全校验。
    APP_ENV: str = "development"
    DEBUG: bool = True

    # 数据库
    DATABASE_HOST: str = "127.0.0.1"
    DATABASE_PORT: int = 3306
    DATABASE_USER: str = "root"
    DATABASE_PASSWORD: str = ""
    DATABASE_NAME: str = "storesync"

    # JWT
    # 开发默认值仅用于本地跑通；生产环境必须通过 .env 或环境变量覆盖为强随机串。
    JWT_SECRET: str = "dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # 微信小程序
    WECHAT_APPID: str = ""
    WECHAT_SECRET: str = ""

    # 腾讯云 COS / STS
    COS_SECRET_ID: str = ""
    COS_SECRET_KEY: str = ""
    COS_BUCKET: str = ""
    COS_REGION: str = ""
    COS_DOMAIN: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_config(self) -> "Settings":
        """R10-B：生产环境启动强制安全校验。

        - APP_ENV != "production"：跳过校验（开发/测试环境宽松）。
        - APP_ENV == "production"：
            * DEBUG 必须为 False（避免 SQL 日志、堆栈泄露）。
            * JWT_SECRET 不得为空、不得为已知占位符、长度必须 >= 32。
        - 错误信息不包含真实密钥值，只描述问题类别。
        """
        if self.APP_ENV != "production":
            return self

        errors: list[str] = []

        if self.DEBUG:
            errors.append("生产环境必须设置 DEBUG=False")

        if self.JWT_SECRET in _PLACEHOLDER_JWT_SECRETS:
            errors.append(
                "生产环境必须提供安全的 JWT_SECRET："
                "不得使用默认占位符或空值，请通过 .env 或环境变量设置"
            )
        elif len(self.JWT_SECRET) < _MIN_JWT_SECRET_LENGTH:
            errors.append(
                f"生产环境 JWT_SECRET 长度不足："
                f"至少需要 {_MIN_JWT_SECRET_LENGTH} 字符的随机字符串"
            )

        if errors:
            # 抛出 ValueError，pydantic 包装为 ValidationError，阻止应用启动
            raise ValueError("；".join(errors))

        return self


settings = Settings()
