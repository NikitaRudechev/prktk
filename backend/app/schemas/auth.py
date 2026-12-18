from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.phone import normalize_phone


class LoginRequest(BaseModel):
    phone: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)


class RegisterRequest(LoginRequest):
    password: str = Field(min_length=6, max_length=72)
    name: str = Field(min_length=1, max_length=100)
    company_name: str | None = Field(default=None, max_length=200)
    inn: str | None = Field(default=None, pattern=r"^(\d{10}|\d{12})$")

    @field_validator("password")
    @classmethod
    def _password_bytes(cls, value: str) -> str:
        # ограничение bcrypt — 72 байта, кириллица занимает по 2
        if len(value.encode()) > 72:
            raise ValueError("Пароль слишком длинный")
        return value

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str
    name: str
    role: str


class UserResponse(BaseModel):
    user: UserOut
