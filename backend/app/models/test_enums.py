from app.models.enums import Permission, UserRole, get_role_permissions, role_has_permission


def test_admin_has_all_permissions() -> None:
    assert get_role_permissions(UserRole.admin) == frozenset(Permission)


def test_clinical_roles_do_not_manage_finance() -> None:
    assert role_has_permission(UserRole.doctor, Permission.patients_manage)
    assert role_has_permission(UserRole.nurse, Permission.visits_manage)
    assert not role_has_permission(UserRole.doctor, Permission.finance_manage)
    assert not role_has_permission(UserRole.nurse, Permission.billing_manage)


def test_revenue_roles_are_scoped_to_revenue_modules() -> None:
    assert role_has_permission(UserRole.finance_staff, Permission.finance_manage)
    assert role_has_permission(UserRole.finance_staff, Permission.billing_manage)
    assert role_has_permission(UserRole.billing_officer, Permission.billing_manage)
    assert role_has_permission(UserRole.insurance_officer, Permission.insurance_manage)
    assert not role_has_permission(UserRole.finance_staff, Permission.patients_manage)


def test_claim_submit_permission_matches_claim_workflow_roles() -> None:
    for role in (UserRole.admin, UserRole.billing_officer, UserRole.insurance_officer):
        assert role_has_permission(role, Permission.insurance_claim_submit)

    assert not role_has_permission(UserRole.finance_staff, Permission.insurance_claim_submit)


def test_operational_support_roles_are_module_scoped() -> None:
    assert role_has_permission(UserRole.lab_technician, Permission.laboratory_manage)
    assert role_has_permission(UserRole.radiology_technician, Permission.radiology_manage)
    assert role_has_permission(UserRole.pharmacist, Permission.pharmacy_manage)
    assert role_has_permission(UserRole.pharmacist, Permission.inventory_manage)
    assert role_has_permission(UserRole.pharmacist, Permission.inpatient_view)
    assert role_has_permission(UserRole.inventory_manager, Permission.inventory_manage)
    assert not role_has_permission(UserRole.inventory_manager, Permission.inpatient_view)
    assert not role_has_permission(UserRole.lab_technician, Permission.billing_manage)


def test_department_manager_can_manage_department_operations_not_admin_settings() -> None:
    assert role_has_permission(UserRole.department_manager, Permission.departments_view)
    assert role_has_permission(UserRole.department_manager, Permission.staff_view)
    assert role_has_permission(UserRole.department_manager, Permission.inventory_manage)
    assert role_has_permission(UserRole.department_manager, Permission.inpatient_manage)
    assert role_has_permission(UserRole.department_manager, Permission.analytics_view)
    assert not role_has_permission(UserRole.department_manager, Permission.admin_settings_manage)
    assert not role_has_permission(UserRole.department_manager, Permission.billing_manage)


def test_inpatient_permissions_follow_clinical_scope() -> None:
    for role in (UserRole.admin, UserRole.doctor, UserRole.nurse, UserRole.receptionist, UserRole.department_manager):
        assert role_has_permission(role, Permission.inpatient_view)
        assert role_has_permission(role, Permission.inpatient_manage)

    for role in (UserRole.lab_technician, UserRole.radiology_technician, UserRole.radiologist, UserRole.pharmacist):
        assert role_has_permission(role, Permission.inpatient_view)
        assert not role_has_permission(role, Permission.inpatient_manage)

    for role in (UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer, UserRole.hr_staff):
        assert not role_has_permission(role, Permission.inpatient_view)
        assert not role_has_permission(role, Permission.inpatient_manage)


def test_emergency_permissions_follow_ed_scope() -> None:
    for role in (UserRole.admin, UserRole.doctor, UserRole.nurse, UserRole.receptionist, UserRole.department_manager):
        assert role_has_permission(role, Permission.emergency_view)
        assert role_has_permission(role, Permission.emergency_manage)

    for role in (UserRole.lab_technician, UserRole.radiology_technician, UserRole.radiologist, UserRole.pharmacist):
        assert role_has_permission(role, Permission.emergency_view)
        assert not role_has_permission(role, Permission.emergency_manage)

    for role in (UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer, UserRole.inventory_manager, UserRole.hr_staff):
        assert not role_has_permission(role, Permission.emergency_view)
        assert not role_has_permission(role, Permission.emergency_manage)


def test_surgery_permissions_follow_or_scope() -> None:
    for role in (UserRole.admin, UserRole.doctor, UserRole.nurse, UserRole.department_manager):
        assert role_has_permission(role, Permission.surgery_view)
        assert role_has_permission(role, Permission.surgery_manage)

    for role in (
        UserRole.receptionist,
        UserRole.lab_technician,
        UserRole.radiology_technician,
        UserRole.radiologist,
        UserRole.pharmacist,
        UserRole.inventory_manager,
        UserRole.finance_staff,
        UserRole.billing_officer,
        UserRole.insurance_officer,
        UserRole.hr_staff,
    ):
        assert not role_has_permission(role, Permission.surgery_view)
        assert not role_has_permission(role, Permission.surgery_manage)


def test_ai_assistant_permissions_are_internal_and_scoped() -> None:
    for role in (
        UserRole.admin,
        UserRole.doctor,
        UserRole.nurse,
        UserRole.finance_staff,
        UserRole.billing_officer,
        UserRole.insurance_officer,
        UserRole.inventory_manager,
        UserRole.department_manager,
    ):
        assert role_has_permission(role, Permission.ai_view)
        assert role_has_permission(role, Permission.ai_use)

    assert role_has_permission(UserRole.admin, Permission.ai_manage)
    for role in (
        UserRole.doctor,
        UserRole.nurse,
        UserRole.finance_staff,
        UserRole.billing_officer,
        UserRole.insurance_officer,
        UserRole.inventory_manager,
        UserRole.department_manager,
    ):
        assert not role_has_permission(role, Permission.ai_manage)

    for role in (
        UserRole.receptionist,
        UserRole.lab_technician,
        UserRole.radiology_technician,
        UserRole.radiologist,
        UserRole.pharmacist,
        UserRole.hr_staff,
    ):
        assert not role_has_permission(role, Permission.ai_view)
        assert not role_has_permission(role, Permission.ai_use)


def test_clinical_documentation_permissions_are_scoped_by_role() -> None:
    for role in (UserRole.admin, UserRole.doctor, UserRole.nurse):
        assert role_has_permission(role, Permission.clinical_view)
        assert role_has_permission(role, Permission.clinical_manage)
        assert role_has_permission(role, Permission.clinical_sign)

    for role in (
        UserRole.finance_staff,
        UserRole.billing_officer,
        UserRole.insurance_officer,
        UserRole.lab_technician,
        UserRole.radiology_technician,
        UserRole.radiologist,
        UserRole.pharmacist,
        UserRole.department_manager,
    ):
        assert role_has_permission(role, Permission.clinical_view)
        assert not role_has_permission(role, Permission.clinical_manage)
        assert not role_has_permission(role, Permission.clinical_sign)

    for role in (UserRole.receptionist, UserRole.inventory_manager, UserRole.hr_staff):
        assert not role_has_permission(role, Permission.clinical_view)
        assert not role_has_permission(role, Permission.clinical_manage)
        assert not role_has_permission(role, Permission.clinical_sign)


def test_hr_staff_can_manage_staff_not_admin_settings() -> None:
    assert role_has_permission(UserRole.hr_staff, Permission.staff_manage)
    assert role_has_permission(UserRole.hr_staff, Permission.departments_view)
    assert not role_has_permission(UserRole.hr_staff, Permission.admin_settings_manage)


def test_all_roles_can_view_notifications_but_only_admin_manages() -> None:
    for role in UserRole:
        assert role_has_permission(role, Permission.notifications_view)
    assert role_has_permission(UserRole.admin, Permission.notifications_manage)
    assert not role_has_permission(UserRole.hr_staff, Permission.notifications_manage)


def test_all_roles_can_view_analytics_but_only_admin_manages() -> None:
    for role in UserRole:
        assert role_has_permission(role, Permission.analytics_view)
    assert role_has_permission(UserRole.admin, Permission.analytics_manage)
    assert not role_has_permission(UserRole.hr_staff, Permission.analytics_manage)
