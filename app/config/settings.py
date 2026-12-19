from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )
    db_url: SecretStr

    secret_key: SecretStr = Field(min_length=32)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    password_min_length: int = 8

    reset_token_expire_minutes: int = 60

    mail_server: str = "localhost"
    mail_port: int = 587
    mail_username: str = ""
    mail_password: SecretStr = SecretStr("")
    mail_from: str = "from@example.com"
    mail_use_tls: bool = True

    frontend_url: str = "http://localhost:8080"

    twilio_account_sid: str
    twilio_auth_token: SecretStr
    twilio_from_number: str

    vapid_public_key: str
    vapid_private_key: SecretStr
    push_notif_subject: str = "mailto:from@example.com"


settings = Settings()  # type: ignore
