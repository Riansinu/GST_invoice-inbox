"""Account and membership audit rows share the mutation transaction."""

from sqlalchemy import select

from app.auth.user_admin import create_user, set_membership
from app.db.audit import AuditLog
from app.db.enums import UserRole
from app.db.users import User, UserClient


def test_user_and_membership_changes_write_audit(upload_context):
    with upload_context.factory() as session:
        actor = session.get(User, upload_context.user_id)
        actor.role = UserRole.ADMIN
        session.commit()
    with upload_context.factory.begin() as session:
        actor = session.get(User, upload_context.user_id)
        created = create_user(session, actor, "new-staff@example.invalid", "test-password")
        assert set_membership(session, actor, created.id, upload_context.outsider_client_id, present=True)
        created_id = created.id
    with upload_context.factory.begin() as session:
        actor = session.get(User, upload_context.user_id)
        assert set_membership(session, actor, created_id, upload_context.outsider_client_id, present=False)
    with upload_context.factory() as session:
        assert session.get(UserClient, (created_id, upload_context.outsider_client_id)) is None
        rows = list(session.scalars(select(AuditLog).where(
            AuditLog.entity_id.in_([str(created_id), f"{created_id}:{upload_context.outsider_client_id}"])
        )))
        assert {row.action for row in rows} == {"create_user", "membership_add", "membership_remove"}


def test_rolled_back_user_change_leaves_no_user_or_audit(upload_context):
    with upload_context.factory() as session:
        actor = session.get(User, upload_context.user_id)
        actor.role = UserRole.ADMIN
        session.commit()
    with upload_context.factory() as session:
        actor = session.get(User, upload_context.user_id)
        create_user(session, actor, "rolled-back@example.invalid", "test-password")
        session.rollback()
    with upload_context.factory() as session:
        assert session.scalar(select(User.id).where(User.username == "rolled-back@example.invalid")) is None
        assert session.scalar(select(AuditLog.id).where(
            AuditLog.action == "create_user", AuditLog.new_value == UserRole.STAFF.value
        )) is None
