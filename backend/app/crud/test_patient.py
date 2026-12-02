from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.crud.patient import PatientLifecycleError, archive_patient, create_patient, reactivate_patient, update_patient
from app.schemas.patient import PatientCreate, PatientUpdate


class _Db:
    def add(self, _obj) -> None:
        return None

    def flush(self) -> None:
        return None

    def refresh(self, _obj) -> None:
        return None


def test_update_patient_preserves_omitted_optional_fields_and_clears_explicit_null() -> None:
    patient = SimpleNamespace(
        phone="555-0100",
        identity_number="FAKE-ID-1001",
        organization="Fake Hospital Partner",
        social_guarantee_number="FAKE-SGN-42",
        archive_number="ARCH-FAKE-7",
        file_number="FILE-FAKE-8",
        blood_group="O+",
        workplace="Example Workshop",
        priority_reason="Manual intake review",
        preferred_language="English",
        address_line1="1 Existing Way",
        city="Baku",
        emergency_contact_name="Grace Hopper",
        insurance_provider_name="Acme Health",
        insurance_provider_id=uuid4(),
        allergies="penicillin",
        notes="Original note",
        updated_by_id=None,
    )
    updater_id = uuid4()

    update_patient(_Db(), patient, PatientUpdate(phone="555-0199"), updated_by_id=updater_id)

    assert patient.phone == "555-0199"
    assert patient.identity_number == "FAKE-ID-1001"
    assert patient.organization == "Fake Hospital Partner"
    assert patient.social_guarantee_number == "FAKE-SGN-42"
    assert patient.archive_number == "ARCH-FAKE-7"
    assert patient.file_number == "FILE-FAKE-8"
    assert patient.blood_group == "O+"
    assert patient.workplace == "Example Workshop"
    assert patient.priority_reason == "Manual intake review"
    assert patient.preferred_language == "English"
    assert patient.address_line1 == "1 Existing Way"
    assert patient.city == "Baku"
    assert patient.emergency_contact_name == "Grace Hopper"
    assert patient.insurance_provider_name == "Acme Health"
    assert patient.insurance_provider_id is not None
    assert patient.allergies == "penicillin"
    assert patient.notes == "Original note"
    assert patient.updated_by_id == updater_id

    update_patient(_Db(), patient, PatientUpdate(notes=None, priority_reason=None))

    assert patient.notes is None
    assert patient.priority_reason is None
    assert patient.address_line1 == "1 Existing Way"


def test_create_patient_assigns_manual_intake_fields() -> None:
    hospital_id = uuid4()
    creator_id = uuid4()

    patient = create_patient(
        _Db(),
        PatientCreate(
            medical_record_number="MRN-FAKE-1001",
            first_name="Ada",
            last_name="Lovelace",
            date_of_birth="1980-01-01",
            gender="female",
            identity_number="FAKE-ID-1001",
            organization="Fake Community Clinic",
            social_guarantee_number="FAKE-SGN-42",
            archive_number="ARCH-FAKE-7",
            file_number="FILE-FAKE-8",
            blood_group="O+",
            workplace="Example Workshop",
            priority_reason="Manual intake review",
            preferred_language="English",
        ),
        hospital_id=hospital_id,
        created_by_id=creator_id,
    )

    assert patient.hospital_id == hospital_id
    assert patient.created_by_id == creator_id
    assert patient.updated_by_id == creator_id
    assert patient.identity_number == "FAKE-ID-1001"
    assert patient.organization == "Fake Community Clinic"
    assert patient.social_guarantee_number == "FAKE-SGN-42"
    assert patient.archive_number == "ARCH-FAKE-7"
    assert patient.file_number == "FILE-FAKE-8"
    assert patient.blood_group == "O+"
    assert patient.workplace == "Example Workshop"
    assert patient.priority_reason == "Manual intake review"
    assert patient.preferred_language == "English"


def test_archive_patient_marks_active_patient_inactive_and_deleted() -> None:
    patient = SimpleNamespace(
        status="active",
        is_deleted=False,
        deleted_at=None,
        deleted_by_id=None,
        updated_by_id=None,
    )
    updater_id = uuid4()

    archive_patient(_Db(), patient, archived_by_id=updater_id)

    assert patient.status == "inactive"
    assert patient.is_deleted is True
    assert patient.deleted_at is not None
    assert patient.deleted_by_id == updater_id
    assert patient.updated_by_id == updater_id


@pytest.mark.parametrize(
    ("status", "is_deleted"),
    [
        ("inactive", False),
        ("inactive", True),
        ("deceased", False),
        ("merged", False),
        ("active", True),
    ],
)
def test_archive_patient_rejects_invalid_transitions(status: str, is_deleted: bool) -> None:
    patient = SimpleNamespace(
        status=status,
        is_deleted=is_deleted,
        deleted_at=None,
        deleted_by_id=None,
        updated_by_id=None,
    )

    with pytest.raises(PatientLifecycleError):
        archive_patient(_Db(), patient, archived_by_id=uuid4())


@pytest.mark.parametrize("is_deleted", [False, True])
def test_reactivate_patient_restores_inactive_patient(is_deleted: bool) -> None:
    deleted_by_id = uuid4() if is_deleted else None
    patient = SimpleNamespace(
        status="inactive",
        is_deleted=is_deleted,
        deleted_at=object() if is_deleted else None,
        deleted_by_id=deleted_by_id,
        updated_by_id=None,
    )
    updater_id = uuid4()

    reactivate_patient(_Db(), patient, reactivated_by_id=updater_id)

    assert patient.status == "active"
    assert patient.is_deleted is False
    assert patient.deleted_at is None
    assert patient.deleted_by_id is None
    assert patient.updated_by_id == updater_id


@pytest.mark.parametrize(
    ("status", "is_deleted"),
    [
        ("active", False),
        ("deceased", False),
        ("merged", False),
        ("active", True),
    ],
)
def test_reactivate_patient_rejects_invalid_transitions(status: str, is_deleted: bool) -> None:
    patient = SimpleNamespace(
        status=status,
        is_deleted=is_deleted,
        deleted_at=None,
        deleted_by_id=None,
        updated_by_id=None,
    )

    with pytest.raises(PatientLifecycleError):
        reactivate_patient(_Db(), patient, reactivated_by_id=uuid4())


class _ProviderDb(_Db):
    def __init__(self, provider) -> None:
        self.provider = provider

    def scalar(self, _statement):
        return self.provider


def test_linking_an_insurance_provider_mirrors_its_name() -> None:
    provider = SimpleNamespace(id=uuid4(), name="Synthetic Payer", is_active=True)
    patient = SimpleNamespace(
        hospital_id=uuid4(),
        insurance_provider_id=None,
        insurance_provider_name="typed by hand",
        updated_by_id=None,
    )

    update_patient(_ProviderDb(provider), patient, PatientUpdate(insurance_provider_id=provider.id))

    assert patient.insurance_provider_id == provider.id
    assert patient.insurance_provider_name == "Synthetic Payer"


def test_inactive_insurance_provider_is_rejected() -> None:
    from fastapi import HTTPException

    provider = SimpleNamespace(id=uuid4(), name="Retired Payer", is_active=False)
    patient = SimpleNamespace(hospital_id=uuid4(), insurance_provider_id=None, insurance_provider_name=None)

    with pytest.raises(HTTPException) as exc_info:
        update_patient(_ProviderDb(provider), patient, PatientUpdate(insurance_provider_id=provider.id))
    assert exc_info.value.status_code == 404
