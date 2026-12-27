from typing import Protocol

from common.dtos import (
    AccountIdentityResponse,
    AccountLogout,
    AccountSession,
    ServiceResponse,
)


class AccountApiGateway(Protocol):
    def get_session(self, fes_session: str | None) -> AccountSession:
        """Fetch and interpret the shared session from the account API."""

    def logout(self, fes_session: str | None) -> AccountLogout:
        """Request logout of the shared session in the account API."""

    def get_shop(self, fes_session: str | None) -> ServiceResponse:
        """Fetch the current account shop from the account API."""

    def save_shop(
        self,
        fes_session: str | None,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        """Create or replace the current account shop in the account API."""

    def register(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        """Forward a manual account registration to the account API."""

    def login(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        """Forward a password login to the account API."""

    def verify_email(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        """Forward an email verification to the account API."""

    def resend_verification(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        """Forward a verification email resend to the account API."""

    def request_password_reset(
        self, body: bytes, content_type: str | None
    ) -> AccountIdentityResponse:
        """Forward a password reset request to the account API."""

    def reset_password(self, body: bytes, content_type: str | None) -> AccountIdentityResponse:
        """Forward a password reset confirmation to the account API."""
