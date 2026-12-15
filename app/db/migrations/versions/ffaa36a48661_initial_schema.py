"""Initial schema for the GST Invoice Inbox."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.types import Money, RateOrQuantity

revision: str = 'ffaa36a48661'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('clients',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=50), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('gstin', sa.String(length=15), nullable=False),
    sa.Column('state_code', sa.String(length=2), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_clients')),
    sa.UniqueConstraint('code', name='uq_clients_code')
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.String(length=100), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.Enum('admin', 'staff', name='user_role', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='1', nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('username', name='uq_users_username')
    )
    op.create_table('audit_log',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('client_id', sa.Integer(), nullable=True),
    sa.Column('entity', sa.String(length=50), nullable=False),
    sa.Column('entity_id', sa.String(length=100), nullable=False),
    sa.Column('action', sa.String(length=50), nullable=False),
    sa.Column('field', sa.String(length=100), nullable=True),
    sa.Column('old_value', sa.Text(), nullable=True),
    sa.Column('new_value', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_audit_log_client_id_clients'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_audit_log_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_log'))
    )
    op.create_table('financial_years',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.Integer(), nullable=False),
    sa.Column('label', sa.String(length=7), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_financial_years_client_id_clients'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_financial_years')),
    sa.UniqueConstraint('client_id', 'label', name='uq_financial_years_client_label')
    )
    op.create_index(op.f('ix_financial_years_client_id'), 'financial_years', ['client_id'], unique=False)
    op.create_table('user_clients',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_user_clients_client_id_clients'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_clients_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'client_id', name=op.f('pk_user_clients'))
    )
    op.create_table('documents',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.Integer(), nullable=False),
    sa.Column('fy_id', sa.Integer(), nullable=False),
    sa.Column('original_name', sa.String(length=255), nullable=False),
    sa.Column('stored_path', sa.String(length=1024), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('mime', sa.String(length=100), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('status', sa.Enum('queued', 'processing', 'failed', 'needs_review', 'ready', 'approved', 'rejected', 'exported', name='workflow_status', native_enum=False, create_constraint=True), server_default='queued', nullable=False),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('ocr_text', sa.Text(), nullable=True),
    sa.Column('extraction_method', sa.String(length=50), nullable=True),
    sa.Column('confidence', sa.Double(), nullable=True),
    sa.Column('uploaded_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_documents_client_id_clients'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['fy_id'], ['financial_years.id'], name=op.f('fk_documents_fy_id_financial_years'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], name=op.f('fk_documents_uploaded_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_documents'))
    )
    op.create_index('ix_documents_client_sha256', 'documents', ['client_id', 'sha256'], unique=False)
    op.create_index('ix_documents_client_status', 'documents', ['client_id', 'status'], unique=False)
    op.create_table('invoices',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('document_id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.Integer(), nullable=False),
    sa.Column('fy_id', sa.Integer(), nullable=False),
    sa.Column('supplier_name', sa.String(length=255), nullable=True),
    sa.Column('supplier_gstin', sa.String(length=15), nullable=True),
    sa.Column('buyer_gstin', sa.String(length=15), nullable=True),
    sa.Column('invoice_no', sa.String(length=100), nullable=True),
    sa.Column('invoice_no_norm', sa.String(length=100), nullable=True),
    sa.Column('invoice_date', sa.Date(), nullable=True),
    sa.Column('place_of_supply_code', sa.String(length=2), nullable=True),
    sa.Column('reverse_charge', sa.Boolean(), server_default='0', nullable=False),
    sa.Column('taxable_total', Money(), nullable=True),
    sa.Column('cgst', Money(), server_default='0.00', nullable=False),
    sa.Column('sgst', Money(), server_default='0.00', nullable=False),
    sa.Column('igst', Money(), server_default='0.00', nullable=False),
    sa.Column('cess', Money(), server_default='0.00', nullable=False),
    sa.Column('round_off', Money(), server_default='0.00', nullable=False),
    sa.Column('grand_total', Money(), nullable=True),
    sa.Column('status', sa.Enum('queued', 'processing', 'failed', 'needs_review', 'ready', 'approved', 'rejected', 'exported', name='workflow_status', native_enum=False, create_constraint=True), server_default='needs_review', nullable=False),
    sa.Column('approved_by', sa.Integer(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('rejection_reason', sa.Text(), nullable=True),
    sa.Column('rejected_by', sa.Integer(), nullable=True),
    sa.Column('rejected_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status != 'rejected' OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) > 0)", name=op.f('ck_invoices_rejected_invoice_requires_reason')),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], name=op.f('fk_invoices_approved_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_invoices_client_id_clients'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], name=op.f('fk_invoices_document_id_documents'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['fy_id'], ['financial_years.id'], name=op.f('fk_invoices_fy_id_financial_years'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['rejected_by'], ['users.id'], name=op.f('fk_invoices_rejected_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_invoices')),
    sa.UniqueConstraint('document_id', name='uq_invoices_document_id')
    )
    op.create_index('ix_invoices_client_fy_supplier_invoice_norm', 'invoices', ['client_id', 'fy_id', 'supplier_gstin', 'invoice_no_norm'], unique=False)
    op.create_index('ix_invoices_client_status', 'invoices', ['client_id', 'status'], unique=False)
    op.create_table('line_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('invoice_id', sa.Integer(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('hsn', sa.String(length=20), nullable=True),
    sa.Column('qty', RateOrQuantity(), nullable=True),
    sa.Column('unit', sa.String(length=30), nullable=True),
    sa.Column('rate', RateOrQuantity(), nullable=True),
    sa.Column('discount', Money(), server_default='0.00', nullable=False),
    sa.Column('taxable_value', Money(), nullable=False),
    sa.Column('tax_rate', RateOrQuantity(), nullable=True),
    sa.Column('cgst', Money(), server_default='0.00', nullable=False),
    sa.Column('sgst', Money(), server_default='0.00', nullable=False),
    sa.Column('igst', Money(), server_default='0.00', nullable=False),
    sa.Column('cess', Money(), server_default='0.00', nullable=False),
    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], name=op.f('fk_line_items_invoice_id_invoices'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_line_items')),
    sa.UniqueConstraint('invoice_id', 'position', name='uq_line_items_invoice_position')
    )
    op.create_index(op.f('ix_line_items_invoice_id'), 'line_items', ['invoice_id'], unique=False)
    op.create_table('validation_results',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('invoice_id', sa.Integer(), nullable=False),
    sa.Column('rule_code', sa.String(length=50), nullable=False),
    sa.Column('severity', sa.Enum('error', 'warning', 'info', name='validation_severity', native_enum=False, create_constraint=True), nullable=False),
    sa.Column('field', sa.String(length=100), nullable=True),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('expected', sa.Text(), nullable=True),
    sa.Column('actual', sa.Text(), nullable=True),
    sa.Column('resolved', sa.Boolean(), server_default='0', nullable=False),
    sa.Column('resolved_by', sa.Integer(), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], name=op.f('fk_validation_results_invoice_id_invoices'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['resolved_by'], ['users.id'], name=op.f('fk_validation_results_resolved_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_validation_results'))
    )
    op.create_index(op.f('ix_validation_results_invoice_id'), 'validation_results', ['invoice_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_validation_results_invoice_id'), table_name='validation_results')
    op.drop_table('validation_results')
    op.drop_index(op.f('ix_line_items_invoice_id'), table_name='line_items')
    op.drop_table('line_items')
    op.drop_index('ix_invoices_client_status', table_name='invoices')
    op.drop_index('ix_invoices_client_fy_supplier_invoice_norm', table_name='invoices')
    op.drop_table('invoices')
    op.drop_index('ix_documents_client_status', table_name='documents')
    op.drop_index('ix_documents_client_sha256', table_name='documents')
    op.drop_table('documents')
    op.drop_table('user_clients')
    op.drop_index(op.f('ix_financial_years_client_id'), table_name='financial_years')
    op.drop_table('financial_years')
    op.drop_table('audit_log')
    op.drop_table('users')
    op.drop_table('clients')
