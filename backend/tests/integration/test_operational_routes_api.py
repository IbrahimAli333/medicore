from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import deps as deps_module
from app.api.v1.endpoints import audit_logs as audit_logs_endpoint
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.appointments.service import AppointmentService
from app.modules.emergency.service import EmergencyService
from app.modules.inventory.service import InventoryService
from app.modules.surgery.service import SurgeryService
from app.modules.staff.models import StaffModuleAssignment, StaffProfile
from app.services import access_control


def test_operational_routes_require_authentication() -> None:
    client = TestClient(app)

    for path in (
        "/api/v1/departments",
        "/api/v1/staff",
        "/api/v1/visits",
        "/api/v1/appointments",
        "/api/v1/appointments/providers",
        f"/api/v1/appointments/slots?doctor_id={uuid4()}&date=2030-01-02",
        "/api/v1/insurance/providers",
        "/api/v1/insurance/policies",
        "/api/v1/insurance/claims",
        "/api/v1/insurance/dashboard",
        "/api/v1/billing/invoices",
        "/api/v1/billing/payments",
        "/api/v1/billing/dashboard",
        "/api/v1/laboratory/dashboard",
        "/api/v1/laboratory/catalog",
        "/api/v1/laboratory/orders",
        "/api/v1/laboratory/audit-events",
        "/api/v1/imaging/dashboard",
        "/api/v1/imaging/modalities",
        "/api/v1/imaging/orders",
        "/api/v1/imaging/audit-events",
        "/api/v1/pharmacy/dashboard",
        "/api/v1/pharmacy/catalog",
        "/api/v1/pharmacy/orders",
        "/api/v1/pharmacy/audit-events",
        "/api/v1/inpatient/dashboard",
        "/api/v1/inpatient/bed-board",
        "/api/v1/inpatient/wards",
        "/api/v1/inpatient/rooms",
        "/api/v1/inpatient/beds",
        "/api/v1/inpatient/admissions",
        "/api/v1/inpatient/queues/discharges",
        "/api/v1/inpatient/queues/transfers",
        "/api/v1/inpatient/queues/medications",
        "/api/v1/inpatient/queues/tasks",
        "/api/v1/inpatient/icu",
        "/api/v1/inpatient/vitals",
        "/api/v1/inpatient/audit-events",
        "/api/v1/ed/dashboard",
        "/api/v1/ed/queues",
        "/api/v1/ed/room-board",
        "/api/v1/ed/acuity-levels",
        "/api/v1/ed/staff-options",
        "/api/v1/ed/rooms",
        "/api/v1/ed/encounters",
        "/api/v1/ed/escalations",
        "/api/v1/ed/audit-events",
        "/api/v1/surgery/dashboard",
        "/api/v1/surgery/calendar",
        "/api/v1/surgery/options",
        "/api/v1/surgery/rooms",
        "/api/v1/surgery/room-board",
        "/api/v1/surgery/cases",
        "/api/v1/surgery/audit-events",
        "/api/v1/ai-assistant/safety-rules",
        "/api/v1/ai-assistant/sessions",
        "/api/v1/ai-assistant/suggestions",
        "/api/v1/ai-assistant/audit-events",
        "/api/v1/clinical/dashboard",
        "/api/v1/clinical/notes",
        "/api/v1/clinical/orders",
        "/api/v1/clinical/queues/orders",
        "/api/v1/clinical/queues/consultations",
        "/api/v1/clinical/queues/unsigned-notes",
        "/api/v1/clinical/care-plans",
        "/api/v1/clinical/discharge-summaries",
        "/api/v1/clinical/audit-events",
        "/api/v1/inventory/dashboard",
        "/api/v1/inventory/department-options",
        "/api/v1/inventory/items",
        "/api/v1/inventory/locations",
        "/api/v1/inventory/stock",
        "/api/v1/inventory/transfers",
        "/api/v1/inventory/purchase-orders",
        "/api/v1/inventory/audit-events",
        "/api/v1/notifications",
        "/api/v1/notifications/unread-count",
        "/api/v1/notifications/activity",
        "/api/v1/analytics/command-center",
        "/api/v1/analytics/departments",
        "/api/v1/audit-logs",
    ):
        response = client.get(path)

        assert response.status_code == 401


class DummySession:
    info: dict[str, object]

    def __init__(self) -> None:
        self.info = {}

    def rollback(self) -> None:
        pass


def _test_user(role: UserRole) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        email=f"{role.value}-{uuid4()}@example.com",
        hashed_password="hashed",
        full_name=f"{role.value} user",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def _attach_active_staff_profile(
    user: User,
    hospital_id,
    *,
    care_setting: str | None = None,
    module_key: str | None = None,
) -> User:
    now = datetime.now(timezone.utc)
    user.staff_profile = StaffProfile(
        id=uuid4(),
        hospital_id=hospital_id,
        user_id=user.id,
        employee_id=f"EMP-{uuid4()}",
        care_setting=care_setting,
        status="active",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    if module_key:
        user.staff_profile.module_assignments = [
            StaffModuleAssignment(
                id=uuid4(),
                hospital_id=hospital_id,
                staff_profile_id=user.staff_profile.id,
                module_key=module_key,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        ]
    return user


def _test_hospital() -> Hospital:
    return Hospital(
        id=uuid4(),
        name="Test Hospital",
        short_name="Test",
        timezone="UTC",
        country="US",
        is_active=True,
    )


@pytest.fixture
def audit_route_overrides(monkeypatch: pytest.MonkeyPatch):
    session = DummySession()
    hospital = _test_hospital()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[deps_module.get_current_hospital] = lambda: hospital
    monkeypatch.setattr(access_control, "record_durable_audit_log", lambda *args, **kwargs: None)
    yield session, hospital
    app.dependency_overrides.clear()


def test_audit_logs_require_audit_permission(audit_route_overrides) -> None:
    session, _hospital = audit_route_overrides
    app.dependency_overrides[deps_module.get_current_user] = lambda: _test_user(UserRole.receptionist)

    response = TestClient(app).get("/api/v1/audit-logs")

    assert response.status_code == 403
    assert session.info == {}


def test_audit_logs_load_for_admin(audit_route_overrides, monkeypatch: pytest.MonkeyPatch) -> None:
    _session, hospital = audit_route_overrides
    admin = _test_user(UserRole.admin)
    audit_id = uuid4()
    app.dependency_overrides[deps_module.get_current_user] = lambda: admin
    monkeypatch.setattr(
        audit_logs_endpoint,
        "get_audit_logs",
        lambda _db, *, hospital_id, skip, limit: [
            AuditLog(
                id=audit_id,
                hospital_id=hospital_id,
                actor_id=admin.id,
                action="admin_view",
                entity_type="audit_log",
                entity_id=str(audit_id),
                created_at=datetime.now(timezone.utc),
            )
        ],
    )

    response = TestClient(app).get("/api/v1/audit-logs")

    assert response.status_code == 200
    assert response.json()[0]["hospital_id"] == str(hospital.id)


def test_receptionist_can_load_appointment_providers_without_staff_admin_access(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, hospital = audit_route_overrides
    receptionist = _attach_active_staff_profile(_test_user(UserRole.receptionist), hospital.id)
    app.dependency_overrides[deps_module.get_current_user] = lambda: receptionist
    monkeypatch.setattr(AppointmentService, "list_scheduling_providers", lambda *args, **kwargs: [])

    client = TestClient(app)

    providers_response = client.get("/api/v1/appointments/providers")
    staff_response = client.get("/api/v1/staff")

    assert providers_response.status_code == 200
    assert providers_response.json() == []
    assert staff_response.status_code == 403
    assert session.info == {}


@pytest.mark.parametrize("role", [UserRole.doctor, UserRole.nurse])
def test_ed_clinical_staff_can_load_minimal_staff_options_without_staff_admin_access(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
    role: UserRole,
) -> None:
    session, hospital = audit_route_overrides
    user = _attach_active_staff_profile(
        _test_user(role),
        hospital.id,
        care_setting="emergency",
        module_key="emergency",
    )
    app.dependency_overrides[deps_module.get_current_user] = lambda: user
    monkeypatch.setattr(EmergencyService, "list_staff_options", lambda *args, **kwargs: [])

    client = TestClient(app)

    options_response = client.get("/api/v1/ed/staff-options")
    staff_response = client.get("/api/v1/staff")

    assert options_response.status_code == 200
    assert options_response.json() == []
    assert staff_response.status_code == 403


def test_unrelated_role_cannot_load_ed_staff_options(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = audit_route_overrides
    receptionist = _attach_active_staff_profile(
        _test_user(UserRole.receptionist),
        hospital.id,
        care_setting="ambulator",
        module_key="appointments",
    )
    app.dependency_overrides[deps_module.get_current_user] = lambda: receptionist
    monkeypatch.setattr(EmergencyService, "list_staff_options", lambda *args, **kwargs: [])

    response = TestClient(app).get("/api/v1/ed/staff-options")

    assert response.status_code == 403


@pytest.mark.parametrize("role", [UserRole.doctor, UserRole.nurse])
def test_surgery_staff_can_load_minimal_options_without_broad_staff_or_inventory_access(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
    role: UserRole,
) -> None:
    _session, hospital = audit_route_overrides
    user = _attach_active_staff_profile(
        _test_user(role),
        hospital.id,
        care_setting="operating_room",
        module_key="surgery",
    )
    app.dependency_overrides[deps_module.get_current_user] = lambda: user
    monkeypatch.setattr(
        SurgeryService,
        "list_options",
        lambda *args, **kwargs: {"staff": [], "inventory_items": [], "stock_locations": []},
    )

    client = TestClient(app)

    options_response = client.get("/api/v1/surgery/options")
    staff_response = client.get("/api/v1/staff")
    inventory_response = client.get("/api/v1/inventory/items")

    assert options_response.status_code == 200
    assert options_response.json() == {"staff": [], "inventory_items": [], "stock_locations": []}
    assert staff_response.status_code == 403
    assert inventory_response.status_code == 403


def test_unrelated_role_cannot_load_surgery_options(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = audit_route_overrides
    receptionist = _attach_active_staff_profile(
        _test_user(UserRole.receptionist),
        hospital.id,
        care_setting="ambulator",
        module_key="appointments",
    )
    app.dependency_overrides[deps_module.get_current_user] = lambda: receptionist
    monkeypatch.setattr(SurgeryService, "list_options", lambda *args, **kwargs: {})

    response = TestClient(app).get("/api/v1/surgery/options")

    assert response.status_code == 403


def test_inventory_manager_can_load_minimal_department_options_without_department_admin_access(
    audit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _session, hospital = audit_route_overrides
    user = _attach_active_staff_profile(
        _test_user(UserRole.inventory_manager),
        hospital.id,
        care_setting="administration",
        module_key="inventory",
    )
    app.dependency_overrides[deps_module.get_current_user] = lambda: user
    monkeypatch.setattr(InventoryService, "list_department_options", lambda *args, **kwargs: [])

    client = TestClient(app)

    options_response = client.get("/api/v1/inventory/department-options")
    departments_response = client.get("/api/v1/departments")

    assert options_response.status_code == 200
    assert options_response.json() == []
    assert departments_response.status_code == 403
