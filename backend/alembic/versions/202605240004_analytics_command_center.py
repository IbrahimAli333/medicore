"""analytics command center scoped assignments

Revision ID: 202605240004
Revises: 202605240003
Create Date: 2026-05-24 04:00:00.000000
"""

from typing import Sequence, Union

from alembic import op

revision: str = "202605240004"
down_revision: Union[str, None] = "202605240003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
        SELECT gen_random_uuid(), sp.id, module_map.module_key, true, now(), now()
        FROM staff_profiles sp
        JOIN users u ON u.id = sp.user_id
        JOIN (
            VALUES
                ('doctor', 'analytics'),
                ('nurse', 'analytics'),
                ('receptionist', 'analytics'),
                ('finance_staff', 'analytics'),
                ('billing_officer', 'analytics'),
                ('insurance_officer', 'analytics'),
                ('lab_technician', 'analytics'),
                ('radiology_technician', 'analytics'),
                ('radiologist', 'analytics'),
                ('pharmacist', 'analytics'),
                ('inventory_manager', 'analytics'),
                ('hr_staff', 'analytics'),
                ('doctor', 'notifications'),
                ('nurse', 'notifications'),
                ('receptionist', 'notifications'),
                ('finance_staff', 'notifications'),
                ('billing_officer', 'notifications'),
                ('insurance_officer', 'notifications'),
                ('lab_technician', 'notifications'),
                ('radiology_technician', 'notifications'),
                ('radiologist', 'notifications'),
                ('pharmacist', 'notifications'),
                ('inventory_manager', 'notifications'),
                ('hr_staff', 'notifications'),
                ('inventory_manager', 'pharmacy')
        ) AS module_map(role, module_key) ON module_map.role = u.role::text
        ON CONFLICT (staff_profile_id, module_key)
        DO UPDATE SET is_active = true, updated_at = now()
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM staff_module_assignments
        WHERE module_key = 'analytics'
        """
    )

