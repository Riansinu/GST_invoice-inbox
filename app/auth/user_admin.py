"""Administrator account and client-membership changes with caller-owned audit transactions."""

from sqlalchemy.orm import Session

from app.audit.writer import write_audit
from app.auth.passwords import hash_password
from app.db.enums import UserRole
from app.db.users import User, UserClient


def create_user(session: Session, actor: User, username: str, password: str,
                role: UserRole = UserRole.STAFF) -> User:
    """Create one account and audit it in the caller's transaction."""
    _require_admin(actor)
    user = User(username=username.strip(), password_hash=hash_password(password), role=role)
    session.add(user)
    session.flush()
    write_audit(session, actor.id, None, "user", str(user.id), "create_user",
                field="role", new=role.value)
    return user


def set_membership(session: Session, actor: User, user_id: int, client_id: int, *, present: bool) -> bool:
    """Add or remove a client membership, writing the audit row in the same transaction."""
    _require_admin(actor)
    key = (user_id, client_id)
    membership = session.get(UserClient, key)
    if present and membership is None:
        session.add(UserClient(user_id=user_id, client_id=client_id))
        write_audit(session, actor.id, client_id, "membership", f"{user_id}:{client_id}",
                    "membership_add", new="present")
        return True
    if not present and membership is not None:
        session.delete(membership)
        write_audit(session, actor.id, client_id, "membership", f"{user_id}:{client_id}",
                    "membership_remove", old="present", new="absent")
        return True
    return False


def _require_admin(actor: User) -> None:
    if actor.role is not UserRole.ADMIN:
        raise PermissionError("Administrator access is required.")
