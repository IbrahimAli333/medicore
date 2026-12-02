from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.user import UserRead
from app.scripts.seed_staff import STAFF


def test_seed_staff_emails_validate_for_auth_me_response() -> None:
    now = datetime.now(timezone.utc)

    for seed in STAFF:
        assert not seed.email.endswith(".test")
        UserRead(
            id=uuid4(),
            email=seed.email,
            full_name=seed.full_name,
            role=seed.role,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
