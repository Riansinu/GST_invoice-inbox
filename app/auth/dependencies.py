"""Authentication and role dependencies for FastAPI routes."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session, sessionmaker

from app.auth.sessions import session_from_request
from app.db.enums import UserRole
from app.db.users import User


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a caller-owned database session for the current request."""
    factory: sessionmaker[Session] = request.app.state.session_factory
    with factory() as session:
        yield session


def current_user(request: Request, session: Annotated[Session, Depends(get_db)]) -> User:
    """Load the active session user or redirect a browser to the login page."""
    payload = session_from_request(request, request.app.state.settings)
    user_id = payload.get("user_id") if payload else None
    user = session.get(User, user_id) if isinstance(user_id, int) else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    request.state.current_user = user
    return user


def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    """Require the authenticated administrator role."""
    if user.role is not UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Administrator access is required.")
    return user
