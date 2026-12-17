"""Idempotently stage generated sample invoices for the real background worker."""

import argparse
import hashlib
import json
import secrets
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.audit.writer import write_audit
from app.auth.passwords import hash_password
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, UserRole
from app.db.users import User, UserClient

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_ROOT = ROOT / "sample_data"


def seed_sample_data(factory: sessionmaker, data_dir: Path, sample_root: Path = SAMPLE_ROOT,
                     *, include_invoices: bool = True) -> dict[str, object]:
    """Create demo workspaces/accounts and queue sample files without duplicating rows."""
    truth = json.loads((sample_root / "ground_truth.json").read_text(encoding="utf-8"))
    entries = truth["entries"]
    credentials: dict[str, str] = {}
    result: dict[str, object] = {"clients": 0, "users": 0, "documents": 0,
                                 "credentials": credentials}
    (data_dir / "uploads").mkdir(parents=True, exist_ok=True)
    with factory() as session:
        admin = session.scalar(select(User).where(User.username == "admin"))
        if admin is None:
            password = secrets.token_urlsafe(18)
            admin = User(username="admin", password_hash=hash_password(password), role=UserRole.ADMIN)
            session.add(admin)
            session.flush()
            credentials["admin"] = password
            result["users"] = int(result["users"]) + 1
            write_audit(session, admin.id, None, "user", str(admin.id), "seed_create")
        staff = session.scalar(select(User).where(User.username == "staff"))
        if staff is None:
            password = secrets.token_urlsafe(18)
            staff = User(username="staff", password_hash=hash_password(password), role=UserRole.STAFF)
            session.add(staff)
            session.flush()
            credentials["staff"] = password
            result["users"] = int(result["users"]) + 1
            write_audit(session, admin.id, None, "user", str(staff.id), "seed_create")

        clients: dict[str, Client] = {}
        for entry in entries:
            source = entry["invoice"]
            code = source["client"]
            if code in clients:
                continue
            client = session.scalar(select(Client).where(Client.code == code))
            if client is None:
                gstin = source["buyer_gstin"]
                client = Client(code=code, name=code.replace("_", " ").title(),
                                gstin=gstin, state_code=gstin[:2])
                session.add(client)
                session.flush()
                result["clients"] = int(result["clients"]) + 1
                write_audit(session, admin.id, client.id, "client", str(client.id), "seed_create")
            clients[code] = client
            for user in (admin, staff if code == "NORTHSTAR" else None):
                if user is not None and session.get(UserClient, (user.id, client.id)) is None:
                    session.add(UserClient(user_id=user.id, client_id=client.id))
                    write_audit(session, admin.id, client.id, "membership",
                                f"{user.id}:{client.id}", "seed_create")
            label = source["fy"]
            fy = session.scalar(select(FinancialYear).where(
                FinancialYear.client_id == client.id, FinancialYear.label == label))
            if fy is None:
                start_year = int(label[:4])
                session.add(FinancialYear(client_id=client.id, label=label,
                                          start_date=date(start_year, 4, 1),
                                          end_date=date(start_year + 1, 3, 31)))
                session.flush()
                write_audit(session, admin.id, client.id, "financial_year", label, "seed_create")

        if include_invoices:
            for entry in entries:
                source = entry["invoice"]
                client = clients[source["client"]]
                fy = session.scalar(select(FinancialYear).where(
                    FinancialYear.client_id == client.id, FinancialYear.label == source["fy"]))
                if fy is None:
                    start_year = int(source["fy"][:4])
                    fy = FinancialYear(client_id=client.id, label=source["fy"],
                                       start_date=date(start_year, 4, 1),
                                       end_date=date(start_year + 1, 3, 31))
                    session.add(fy)
                    session.flush()
                    write_audit(session, admin.id, client.id, "financial_year", source["fy"],
                                "seed_create")
                name = entry["file"]
                exists = session.scalar(select(Document.id).where(
                    Document.client_id == client.id, Document.original_name == name))
                if exists is not None:
                    continue
                source_path = sample_root / name
                target = data_dir / "uploads" / f"seed-{name}"
                if not target.exists():
                    target.write_bytes(source_path.read_bytes())
                content = target.read_bytes()
                mime = {".pdf": "application/pdf", ".jpg": "image/jpeg",
                        ".jpeg": "image/jpeg", ".png": "image/png",
                        ".tif": "image/tiff", ".tiff": "image/tiff"}[target.suffix.lower()]
                doc = Document(client_id=client.id, fy_id=fy.id, original_name=name,
                               stored_path=str(target.resolve()), sha256=hashlib.sha256(content).hexdigest(),
                               mime=mime, size=len(content), status=DocumentStatus.QUEUED,
                               uploaded_by=admin.id)
                session.add(doc)
                session.flush()
                result["documents"] = int(result["documents"]) + 1
                write_audit(session, admin.id, client.id, "document", str(doc.id), "seed_upload",
                            new={"filename": name})
        session.commit()
    return result


def main() -> None:
    """Seed the configured database and print new credentials only once."""
    from app.config import get_settings
    from app.db.session import make_engine, make_session_factory

    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="Create identities and clients only")
    args = parser.parse_args()
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    factory = make_session_factory(make_engine(settings.database_url))
    result = seed_sample_data(factory, settings.data_dir, include_invoices=not args.smoke)
    print(f"Seeded {result['clients']} clients; queued {result['documents']} documents.")
    for username, password in result["credentials"].items():
        print(f"Generated {username} password (save it now): {password}")


if __name__ == "__main__":
    main()
