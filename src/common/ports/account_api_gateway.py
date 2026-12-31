from typing import Protocol

from common.dtos import (
    AccountIdentityRequest,
    AccountIdentityResponse,
    AccountLogout,
    AccountRequestContext,
    AccountSession,
    ServiceResponse,
)


class AccountApiGateway(Protocol):
    def get_session(self, context: AccountRequestContext) -> AccountSession:
        """Fetch and interpret the shared session from the account API."""

    def logout(self, context: AccountRequestContext) -> AccountLogout:
        """Request logout of the shared session in the account API."""

    def get_shop(self, context: AccountRequestContext) -> ServiceResponse:
        """Fetch the current account shop from the account API."""

    def save_shop(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
    ) -> ServiceResponse:
        """Create or replace the current account shop in the account API."""

    def get_shop_specs(
        self,
        context: AccountRequestContext,
        query_string: str = "",
    ) -> ServiceResponse:
        """Fetch the current account shop specs from the account API."""

    def save_shop_specs(
        self,
        context: AccountRequestContext,
        body: bytes,
        content_type: str | None,
        query_string: str = "",
    ) -> ServiceResponse:
        """Save the current account shop specs in the account API."""

    def register(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward a manual account registration to the account API."""

    def login(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward a password login to the account API."""

    def verify_email(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward an email verification to the account API."""

    def resend_verification(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward a verification email resend to the account API."""

    def request_password_reset(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward a password reset request to the account API."""

    def reset_password(self, request: AccountIdentityRequest) -> AccountIdentityResponse:
        """Forward a password reset confirmation to the account API."""
