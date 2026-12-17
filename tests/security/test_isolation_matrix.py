"""Router-discovered isolation matrix for client-scoped endpoints."""

from decimal import Decimal

from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus, UserRole, ValidationSeverity
from app.db.invoices import Invoice
from app.db.users import User, UserClient
from app.db.validation import ValidationResult

CLIENT_ROUTE_CASES = {
    ("GET", "/clients/{client_id}"),
    ("POST", "/clients/{client_id}/upload"),
    ("POST", "/clients/{client_id}/upload/bulk"),
    ("POST", "/clients/{client_id}/documents/{document_id}/retry"),
    ("GET", "/clients/{client_id}/documents/{document_id}/file"),
    ("GET", "/clients/{client_id}/documents/{document_id}/review"),
    ("GET", "/clients/{client_id}/inbox"),
    ("POST", "/clients/{client_id}/invoices/{invoice_id}/save"),
    ("POST", "/clients/{client_id}/validation/{result_id}/resolve"),
    ("POST", "/clients/{client_id}/invoices/{invoice_id}/approve"),
    ("POST", "/clients/{client_id}/invoices/{invoice_id}/reject"),
    ("GET", "/clients/{client_id}/exports/csv"),
    ("GET", "/clients/{client_id}/exports/tally.xml"),
    ("GET", "/clients/{client_id}/register"),
    ("GET", "/clients/{client_id}/dashboard"),
    ("GET", "/clients/{client_id}/audit"),
}


def test_every_client_route_is_discovered_and_scoped(upload_context):
    """A client route without a wrong-user case fails this matrix."""
    with upload_context.factory() as session:
        other_staff = User(username="south-staff@example.invalid", password_hash="test-hash", role=UserRole.STAFF)
        admin = User(username="security-admin@example.invalid", password_hash="test-hash", role=UserRole.ADMIN)
        session.add_all([other_staff, admin])
        session.flush()
        session.add_all([
            UserClient(user_id=other_staff.id, client_id=upload_context.outsider_client_id),
            UserClient(user_id=admin.id, client_id=upload_context.client_id),
            UserClient(user_id=admin.id, client_id=upload_context.outsider_client_id),
        ])
        foreign_document = session.get(Document, upload_context.outsider_document_id)
        foreign_invoice = Invoice(
            document_id=foreign_document.id, client_id=upload_context.outsider_client_id,
            fy_id=foreign_document.fy_id, supplier_gstin="29AABCT1332L1ZA", invoice_no="PRIVATE-1",
            invoice_no_norm="PRIVATE1", taxable_total=Decimal("100.00"), cgst=Decimal("9.00"),
            sgst=Decimal("9.00"), igst=Decimal("0.00"), grand_total=Decimal("118.00"),
            status=InvoiceStatus.NEEDS_REVIEW,
        )
        session.add(foreign_invoice)
        session.flush()
        validation = ValidationResult(invoice_id=foreign_invoice.id, rule_code="PRIVATE_RULE",
                                      severity=ValidationSeverity.WARNING, message="Private finding")
        session.add(validation)
        foreign_document.status = DocumentStatus.NEEDS_REVIEW
        session.commit()
        ids = (foreign_invoice.id, validation.id)

    paths = upload_context.client.app.openapi()["paths"]
    discovered = {
        (method.upper(), path)
        for path, methods in paths.items() if "{client_id}" in path
        for method in methods
    }
    assert discovered == CLIENT_ROUTE_CASES

    cases = {
        ("GET", "/clients/{client_id}"): {},
        ("POST", "/clients/{client_id}/upload"): {
            "data": {"csrf_token": upload_context.csrf_token, "fy_id": str(upload_context.fy_id)},
            "files": {"upload": ("private.pdf", b"%PDF-1.4", "application/pdf")},
        },
        ("POST", "/clients/{client_id}/upload/bulk"): {
            "data": {"csrf_token": upload_context.csrf_token, "fy_id": str(upload_context.fy_id)},
            "files": [("uploads", ("private.pdf", b"%PDF-1.4", "application/pdf"))],
        },
        ("POST", "/clients/{client_id}/documents/{document_id}/retry"): {
            "data": {"csrf_token": upload_context.csrf_token},
        },
        ("GET", "/clients/{client_id}/documents/{document_id}/file"): {},
        ("GET", "/clients/{client_id}/documents/{document_id}/review"): {},
        ("GET", "/clients/{client_id}/inbox"): {},
        ("POST", "/clients/{client_id}/invoices/{invoice_id}/save"): {
            "data": {"csrf_token": upload_context.csrf_token},
        },
        ("POST", "/clients/{client_id}/validation/{result_id}/resolve"): {
            "data": {"csrf_token": upload_context.csrf_token},
        },
        ("POST", "/clients/{client_id}/invoices/{invoice_id}/approve"): {
            "data": {"csrf_token": upload_context.csrf_token},
        },
        ("POST", "/clients/{client_id}/invoices/{invoice_id}/reject"): {
            "data": {"csrf_token": upload_context.csrf_token, "reason": "test"},
        },
        ("GET", "/clients/{client_id}/exports/csv"): {"params": {"month": "2026-05"}},
        ("GET", "/clients/{client_id}/exports/tally.xml"): {"params": {"month": "2026-05"}},
        ("GET", "/clients/{client_id}/register"): {"params": {"month": "2026-05"}},
        ("GET", "/clients/{client_id}/dashboard"): {},
        ("GET", "/clients/{client_id}/audit"): {},
    }
    document_id = upload_context.outsider_document_id
    invoice_id, result_id = ids
    for method, path in sorted(CLIENT_ROUTE_CASES):
        url = path.replace("{client_id}", str(upload_context.outsider_client_id))
        url = url.replace("{document_id}", str(document_id))
        url = url.replace("{invoice_id}", str(invoice_id)).replace("{result_id}", str(result_id))
        response = getattr(upload_context.client, method.lower())(url, **cases[(method, path)])
        assert response.status_code == 404, f"{method} {path}: {response.status_code} {response.text}"
        assert "PRIVATE-1" not in response.text and "Private finding" not in response.text
