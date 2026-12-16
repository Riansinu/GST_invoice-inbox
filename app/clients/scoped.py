"""Client membership scoped query helpers."""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import current_user, get_db
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.users import User, UserClient


class ScopedData:
    """Queries that restrict every client record to the current user's memberships."""

    def __init__(self, session: Session, user: User) -> None:
        self.session = session
        self.user = user

    def clients(self) -> list[Client]:
        """List only workspaces where the current user has membership."""
        statement = (
            select(Client)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(UserClient.user_id == self.user.id)
            .order_by(Client.name)
        )
        return list(self.session.scalars(statement))

    def client(self, client_id: int) -> Client:
        """Load a member workspace or conceal its existence with a 404."""
        statement = (
            select(Client)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(Client.id == client_id, UserClient.user_id == self.user.id)
        )
        client = self.session.scalar(statement)
        if client is None:
            raise HTTPException(status_code=404, detail="Client not found.")
        return client

    def financial_year(self, client_id: int, fy_id: int) -> FinancialYear:
        """Load a financial year through the user's client membership."""
        statement = (
            select(FinancialYear)
            .join(Client, Client.id == FinancialYear.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                FinancialYear.id == fy_id,
                FinancialYear.client_id == client_id,
                UserClient.user_id == self.user.id,
            )
        )
        financial_year = self.session.scalar(statement)
        if financial_year is None:
            raise HTTPException(status_code=404, detail="Financial year not found.")
        return financial_year

    def document(self, client_id: int, document_id: int) -> Document:
        """Load a client document only through an active membership join."""
        statement = (
            select(Document)
            .join(Client, Client.id == Document.client_id)
            .join(UserClient, UserClient.client_id == Client.id)
            .where(
                Document.id == document_id,
                Document.client_id == client_id,
                UserClient.user_id == self.user.id,
            )
        )
        document = self.session.scalar(statement)
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return document


def get_scoped_data(
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> ScopedData:
    """Provide route handlers with membership-scoped access to client records."""
    return ScopedData(session, user)
