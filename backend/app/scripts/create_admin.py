"""Create or promote a platform administrator account.

Usage:
    uv run python -m app.scripts.create_admin --email admin@example.com --password StrongPass123!
    uv run python -m app.scripts.create_admin --email admin@example.com --password StrongPass123! --first-name Admin --last-name User
"""

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.security import get_password_hash
from app.modules.users.enums import UserStatus
from app.modules.users.repository import UserRepository


async def create_or_promote_admin(
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    update_password: bool = False,
) -> str:
    normalized = email.strip().lower()
    now = datetime.now(UTC)
    async with async_session_maker() as session:
        repo = UserRepository(session)
        existing = await repo.get_by_email(normalized)
        if existing is not None:
            updates: dict[str, Any] = {
                "is_superuser": True,
                "is_verified": True,
                "status": UserStatus.ACTIVE,
                "is_deleted": False,
                "banned_until": None,
                "terms_version": existing.terms_version
                or settings.CURRENT_TERMS_VERSION,
                "terms_accepted_at": existing.terms_accepted_at or now,
                "profile_completed_at": existing.profile_completed_at or now,
            }
            if update_password:
                updates["hashed_password"] = get_password_hash(password)
                updates["session_version"] = existing.session_version + 1
            await repo.update(existing, exclude_none=False, **updates)
            await session.commit()
            return f"Promoted existing user {normalized} to administrator."

        await repo.create(
            email=normalized,
            hashed_password=get_password_hash(password),
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            is_verified=True,
            is_superuser=True,
            status=UserStatus.ACTIVE,
            terms_version=settings.CURRENT_TERMS_VERSION,
            terms_accepted_at=now,
            profile_completed_at=now,
        )
        await session.commit()
        return f"Created administrator account {normalized}."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create or promote a YupiBoard admin.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument(
        "--password", required=True, help="Admin password (min 8 chars)"
    )
    parser.add_argument("--first-name", default="Platform", help="Admin first name")
    parser.add_argument("--last-name", default="Admin", help="Admin last name")
    parser.add_argument(
        "--update-password",
        action="store_true",
        help="Also reset password if the user already exists",
    )
    args = parser.parse_args(argv)
    if len(args.password) < 8:
        print("Error: password must be at least 8 characters.", file=sys.stderr)
        return 1
    result = asyncio.run(
        create_or_promote_admin(
            email=args.email,
            password=args.password,
            first_name=args.first_name,
            last_name=args.last_name,
            update_password=args.update_password,
        )
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
