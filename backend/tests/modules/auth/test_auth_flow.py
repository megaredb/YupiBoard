import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_action_token, hash_token
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.users.enums import UserStatus
from app.modules.users.repository import UserRepository


@pytest.mark.asyncio
async def test_registration_errors(async_client: AsyncClient) -> None:
    email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": email,
        "password": "password1234",
        "first_name": "User",
        "last_name": "1",
    }

    # First registration OK
    r1 = await async_client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201

    # Duplicate registration returns 409 Conflict
    r2 = await async_client.post("/api/v1/auth/register", json=payload)
    assert r2.status_code == 409
    assert "already registered" in r2.json()["detail"].lower()

    # Short password returns 422 Unprocessable Entity
    r3 = await async_client.post(
        "/api/v1/auth/register",
        json={"email": f"new_{uuid.uuid4().hex[:8]}@example.com", "password": "short"},
    )
    assert r3.status_code == 422


@pytest.mark.asyncio
async def test_login_errors(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    email = f"login_err_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "validpassword123"

    # Register active user
    await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": pwd,
            "first_name": "Login",
            "last_name": "User",
        },
    )

    # Wrong password returns 401
    r_wrong_pwd = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "incorrectpassword"},
    )
    assert r_wrong_pwd.status_code == 401

    # Non-existent email returns 401
    r_no_user = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody_exists@example.com", "password": pwd},
    )
    assert r_no_user.status_code == 401

    # Banned user returns 403
    user_repo = UserRepository(db_session)
    user = await user_repo.get_by_email(email)
    assert user is not None
    await user_repo.update(user, status=UserStatus.BANNED)
    await db_session.commit()

    r_deact = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pwd},
    )
    assert r_deact.status_code == 403
    assert "banned" in r_deact.json()["detail"].lower()


@pytest.mark.asyncio
async def test_refresh_token_edge_cases(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    # Missing token returns 401
    r_empty = await async_client.post("/api/v1/auth/refresh", json={})
    assert r_empty.status_code == 401

    # Invalid token string returns 401
    r_invalid = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": "not-a-jwt"}
    )
    assert r_invalid.status_code == 401

    # Register user and get valid refresh token
    email = f"ref_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "password123",
            "first_name": "Ref",
            "last_name": "User",
        },
    )
    refresh_token = reg.json()["refresh_token"]

    # Cookie-based refresh
    cookie_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refresh_token": refresh_token},
    )
    assert cookie_res.status_code == 200
    assert "access_token" in cookie_res.json()
    new_refresh = cookie_res.json()["refresh_token"]

    # Trying to reuse the old refresh token (revoked) returns 401
    reuse_res = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert reuse_res.status_code == 401

    # Expired token in DB returns 401
    token_repo = RefreshTokenRepository(db_session)
    token_obj = await token_repo.get_by_hash(hash_token(new_refresh))
    assert token_obj is not None
    token_obj.expires_at = datetime.now(UTC) - timedelta(days=1)
    await db_session.commit()

    expired_res = await async_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": new_refresh}
    )
    assert expired_res.status_code == 401


@pytest.mark.asyncio
async def test_email_verification_flow(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    from unittest.mock import AsyncMock, patch

    from app.core.mail import MailService

    sent_tokens: list[str] = []

    async def capture_verify(_email: str, token: str) -> None:
        sent_tokens.append(token)

    email = f"verify_{uuid.uuid4().hex[:8]}@example.com"
    with patch.object(
        MailService,
        "send_verification_email",
        new=AsyncMock(side_effect=capture_verify),
    ):
        reg = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "password123",
                "first_name": "Verify",
                "last_name": "User",
            },
        )
        assert reg.status_code == 201
        user_data = reg.json()["user"]
        access_token = reg.json()["access_token"]
        assert user_data["is_verified"] is False
        user_id = user_data["id"]
        first_token = sent_tokens[-1]

        # Resending invalidates the previous verification token (SRS BR-15)
        resend = await async_client.post(
            "/api/v1/auth/resend-verification",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert resend.status_code == 200
        second_token = sent_tokens[-1]
        assert second_token != first_token

    old_res = await async_client.post(
        "/api/v1/auth/verify-email", json={"token": first_token}
    )
    assert old_res.status_code == 400

    # Valid newest token succeeds once
    v_res = await async_client.post(
        "/api/v1/auth/verify-email", json={"token": second_token}
    )
    assert v_res.status_code == 200
    assert v_res.json()["is_verified"] is True

    # Reusing the same token is rejected (single-use per SRS BR-15)
    v_re = await async_client.post(
        "/api/v1/auth/verify-email", json={"token": second_token}
    )
    assert v_re.status_code == 400

    # Invalid action token returns 400
    bad_token = create_action_token(subject=user_id, action="wrong_action")
    bad_res = await async_client.post(
        "/api/v1/auth/verify-email", json={"token": bad_token}
    )
    assert bad_res.status_code in (400, 401)


@pytest.mark.asyncio
async def test_password_recovery_and_reset_flow(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    from app.core.mail import MailService

    email = f"reset_{uuid.uuid4().hex[:8]}@example.com"
    old_password = "oldpassword123"
    new_password = "newstrongpassword456"

    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": old_password,
            "first_name": "Reset",
            "last_name": "User",
        },
    )
    user_id = reg.json()["user"]["id"]

    # Request password recovery for existing user and intercept real token
    with patch.object(
        MailService, "send_password_reset_email", autospec=True
    ) as mock_send:
        rec_res = await async_client.post(
            "/api/v1/auth/password-recovery", json={"email": email}
        )
        assert rec_res.status_code == 200
        assert "instructions" in rec_res.json()["message"].lower()
        mock_send.assert_called_once()
        reset_token = mock_send.call_args[0][2]

    # Request password recovery for non-existent user returns 200 without leak
    rec_no_user = await async_client.post(
        "/api/v1/auth/password-recovery", json={"email": "nobody@example.com"}
    )
    assert rec_no_user.status_code == 200

    # Unrecognized token fails with 400
    fake_token = create_action_token(subject=user_id, action="reset_password")
    bad_res = await async_client.post(
        "/api/v1/auth/reset-password",
        json={"token": fake_token, "new_password": new_password},
    )
    assert bad_res.status_code == 400
    assert "unrecognized" in bad_res.json()["detail"].lower()

    # Reset password with valid token
    reset_res = await async_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": new_password},
    )
    assert reset_res.status_code == 200
    assert "successfully" in reset_res.json()["message"].lower()

    # Replay prevention: reusing the token fails with 400
    replay_res = await async_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "AnotherPassword789!"},
    )
    assert replay_res.status_code == 400
    assert "already been used" in replay_res.json()["detail"].lower()

    # Verify old password fails
    login_old = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": old_password},
    )
    assert login_old.status_code == 401

    # Verify new password succeeds
    login_new = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": new_password},
    )
    assert login_new.status_code == 200

    # Invalidation on new reset request test:
    # 1. Request recovery -> token_1
    with patch.object(
        MailService, "send_password_reset_email", autospec=True
    ) as mock_send_1:
        await async_client.post("/api/v1/auth/password-recovery", json={"email": email})
        token_1 = mock_send_1.call_args[0][2]

    # 2. Request recovery again -> token_2 (invalidates token_1)
    with patch.object(
        MailService, "send_password_reset_email", autospec=True
    ) as mock_send_2:
        await async_client.post("/api/v1/auth/password-recovery", json={"email": email})
        token_2 = mock_send_2.call_args[0][2]

    # token_1 should now be rejected as already used/invalidated
    res_token_1 = await async_client.post(
        "/api/v1/auth/reset-password",
        json={"token": token_1, "new_password": "NewestPassword1!"},
    )
    assert res_token_1.status_code == 400
    assert "already been used" in res_token_1.json()["detail"].lower()

    # token_2 should succeed
    res_token_2 = await async_client.post(
        "/api/v1/auth/reset-password",
        json={"token": token_2, "new_password": "NewestPassword1!"},
    )
    assert res_token_2.status_code == 200


@pytest.mark.asyncio
async def test_google_auth_flow(async_client: AsyncClient) -> None:
    from app.core.config import settings

    google_client_id = "test-google-client-id-xyz"
    google_sub = f"sub_{uuid.uuid4().hex[:8]}"
    email = f"google_{uuid.uuid4().hex[:8]}@example.com"
    mock_claims = {
        "aud": google_client_id,
        "email_verified": True,
        "sub": google_sub,
        "email": email,
        "name": "Google User",
        "picture": "https://example.com/avatar.jpg",
    }

    # Test Google signup with valid token
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch("google.oauth2.id_token.verify_oauth2_token", return_value=mock_claims),
    ):
        res = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res.status_code == 200
        data = res.json()
        assert data["user"]["email"] == email
        assert data["user"]["first_name"] == "Google"
        assert data["user"]["last_name"] == "User"
        assert data["user"]["avatar_url"] == "https://example.com/avatar.jpg"
        assert data["user"]["is_verified"] is True
        assert data["user"]["has_password"] is False
        # Google fills the names, but the user still confirms them on "complete profile".
        assert data["user"]["profile_completed_at"] is None
        assert "access_token" in data

    # Test Google signin for existing user
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch("google.oauth2.id_token.verify_oauth2_token", return_value=mock_claims),
    ):
        res2 = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res2.status_code == 200
        assert res2.json()["user"]["email"] == email

    # Test server not configured with GOOGLE_CLIENT_ID
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", ""),
        patch("google.oauth2.id_token.verify_oauth2_token", return_value=mock_claims),
    ):
        res_no_config = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res_no_config.status_code == 400
        assert "not configured" in res_no_config.json()["detail"].lower()

    # Test token audience mismatch
    bad_aud_claims = {**mock_claims, "aud": "wrong-client-id"}
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch(
            "google.oauth2.id_token.verify_oauth2_token", return_value=bad_aud_claims
        ),
    ):
        res_bad_aud = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res_bad_aud.status_code == 400
        assert "audience" in res_bad_aud.json()["detail"].lower()

    # Test email_verified is False
    unverified_claims = {**mock_claims, "email_verified": False}
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch(
            "google.oauth2.id_token.verify_oauth2_token",
            return_value=unverified_claims,
        ),
    ):
        res_unverified = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res_unverified.status_code == 400
        assert "not verified" in res_unverified.json()["detail"].lower()

    # Test account collision guard: existing user with different google_sub
    collision_claims = {
        **mock_claims,
        "sub": "completely-different-sub",
        "email": email,  # same email already linked to google_sub above
    }
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch(
            "google.oauth2.id_token.verify_oauth2_token",
            return_value=collision_claims,
        ),
    ):
        res_collision = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
        assert res_collision.status_code == 409
        assert "already linked" in res_collision.json()["detail"].lower()

    # Test invalid Google token
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch(
            "google.oauth2.id_token.verify_oauth2_token",
            side_effect=ValueError("Invalid Google token"),
        ),
    ):
        err_res = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "invalid-token"}
        )
        assert err_res.status_code == 400

    # Test Google token missing required claims (e.g. no email)
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", google_client_id),
        patch(
            "google.oauth2.id_token.verify_oauth2_token",
            return_value={
                "aud": google_client_id,
                "email_verified": True,
                "sub": "12345",
            },
        ),
    ):
        err_claims = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "missing-claims"}
        )
        assert err_claims.status_code == 400


@pytest.mark.asyncio
async def test_auth_service_edge_cases(db_session: AsyncSession) -> None:
    from app.core.exceptions import (
        NotFoundException,
    )
    from app.core.mail import MailService
    from app.modules.auth.repository import RefreshTokenRepository
    from app.modules.auth.service import AuthService
    from app.modules.users.repository import UserRepository

    user_repo = UserRepository(db_session)
    token_repo = RefreshTokenRepository(db_session)
    mail_service = MailService()
    auth_service = AuthService(user_repo, token_repo, mail_service)

    # Logout by user_id
    user = await user_repo.create(
        email=f"edge_{uuid.uuid4().hex[:8]}@example.com",
        hashed_password="pwd",
        first_name="Edge",
        last_name="User",
    )
    await auth_service.logout(None, user.id)

    # verify_email for non-existent user
    ghost_verify_token = create_action_token(
        subject=str(uuid.uuid4()), action="verify_email"
    )
    with pytest.raises(NotFoundException):
        await auth_service.verify_email(ghost_verify_token)

    # confirm_password_reset for non-existent user
    ghost_reset_token = create_action_token(
        subject=str(uuid.uuid4()), action="reset_password"
    )
    with pytest.raises(NotFoundException):
        await auth_service.confirm_password_reset(ghost_reset_token, "newpwd12345")


@pytest.mark.asyncio
async def test_google_auth_fills_missing_names_of_existing_account(
    async_client: AsyncClient,
) -> None:
    from app.core.config import settings

    email = f"linked_{uuid.uuid4().hex[:8]}@example.com"
    r_register = await async_client.post(
        "/api/v1/auth/register", json={"email": email, "password": "Password123"}
    )
    assert r_register.status_code in (200, 201)
    assert r_register.json()["user"]["first_name"] is None

    claims = {
        "aud": "test-google-client-id-xyz",
        "email_verified": True,
        "sub": f"sub_{uuid.uuid4().hex[:8]}",
        "email": email,
        "given_name": "Linked",
        "family_name": "Person",
        "picture": "https://example.com/linked.jpg",
    }
    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", claims["aud"]),
        patch("google.oauth2.id_token.verify_oauth2_token", return_value=claims),
    ):
        res = await async_client.post(
            "/api/v1/auth/google", json={"id_token": "valid-mock-token"}
        )
    assert res.status_code == 200
    user = res.json()["user"]
    assert user["first_name"] == "Linked"
    assert user["last_name"] == "Person"
    assert user["avatar_url"] == "https://example.com/linked.jpg"
    assert user["has_password"] is True
