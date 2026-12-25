# Import every module that defines a model here: Alembic only sees tables registered in
# Base.metadata, and a model registers itself when its module is imported.
from app.models.user import User
from app.models.user_session import UserSession

__all__ = ["User", "UserSession"]
