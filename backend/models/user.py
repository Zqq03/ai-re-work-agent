import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Enum, DateTime

from db.session import Base


class UserRole(str, enum.Enum):
    DEVELOPER = "developer"      # 普通开发人员
    ONCALL_ENGINEER = "oncall"  # 值班工程师
    ADMIN = "admin"              # 系统管理员


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    username = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.DEVELOPER)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
