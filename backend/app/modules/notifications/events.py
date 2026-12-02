from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.modules.notifications.service import NotificationService


def tr(en: str, az: str, ru: str) -> dict[str, str]:
    return {"en": en, "az": az, "ru": ru}


def _plain(value: object) -> object:
    """Enum members format as 'ClaimStatus.approved' in f-strings; use the stored value."""
    return value.value if isinstance(value, Enum) else value


# Status words shown inside notification sentences, per language (en, az, ru).
# The Azerbaijani wording matches the status badges in the web app.
_STATUS_LABELS: dict[str, dict[str, tuple[str, str, str]]] = {
    "appointment": {
        "scheduled": ("scheduled", "planlaşdırılıb", "запланирована"),
        "confirmed": ("confirmed", "təsdiqlənib", "подтверждена"),
        "checked_in": ("checked in", "qəbul edilib", "пациент прибыл"),
        "in_progress": ("in progress", "icradadır", "идёт приём"),
        "completed": ("completed", "tamamlanıb", "завершена"),
        "no_show": ("no-show", "pasiyent gəlmədi", "неявка"),
        "cancelled": ("cancelled", "ləğv edilib", "отменена"),
    },
    "claim": {
        "pending": ("pending", "gözləmədə", "ожидает"),
        "submitted": ("submitted", "təqdim edilib", "подано"),
        "approved": ("approved", "təsdiqlənib", "одобрено"),
        "partially_approved": ("partially approved", "qismən təsdiqlənib", "частично одобрено"),
        "denied": ("denied", "rədd edilib", "отклонено"),
    },
    "invoice": {
        "draft": ("draft", "qaralama", "черновик"),
        "issued": ("issued", "təqdim edilib", "выставлен"),
        "partially_paid": ("partially paid", "qismən ödənib", "частично оплачен"),
        "paid": ("paid", "ödənib", "оплачен"),
        "voided": ("voided", "ləğv edilib", "аннулирован"),
        "refunded": ("refunded", "geri qaytarılıb", "возвращён"),
    },
    "admission": {
        "pending": ("pending", "gözləmədə", "ожидает"),
        "admitted": ("admitted", "yerləşdirilib", "госпитализирован"),
        "transferred": ("transferred", "köçürülüb", "переведён"),
        "discharged": ("discharged", "evə yazılıb", "выписан"),
        "deceased": ("deceased", "vəfat edib", "умер"),
    },
    "transfer": {
        "draft": ("draft", "qaralama", "черновик"),
        "requested": ("requested", "tələb edilib", "запрошено"),
        "approved": ("approved", "təsdiqlənib", "одобрено"),
        "in_transit": ("in transit", "yoldadır", "в пути"),
        "completed": ("completed", "tamamlanıb", "завершено"),
        "rejected": ("rejected", "rədd edilib", "отклонено"),
        "cancelled": ("cancelled", "ləğv edilib", "отменено"),
    },
    "finding_severity": {
        "critical": ("Critical", "kritik", "критическая"),
        "urgent": ("Urgent", "təcili", "срочная"),
    },
    "disposition": {
        "home": ("home", "evə", "домой"),
        "transfer": ("transfer", "başqa müəssisəyə köçürmə", "перевод"),
        "deceased": ("deceased", "vəfat", "смерть"),
        "rehab": ("rehab", "reabilitasiya", "реабилитация"),
        "nursing_facility": ("nursing facility", "qulluq müəssisəsi", "учреждение ухода"),
    },
    "staff": {
        "active": ("active", "aktiv", "активен"),
        "suspended": ("suspended", "dayandırılıb", "приостановлен"),
        "on_leave": ("on leave", "məzuniyyətdə", "в отпуске"),
        "terminated": ("terminated", "xitam verilib", "уволен"),
        "unknown": ("unknown", "naməlum", "неизвестно"),
    },
}


def _status(kind: str, value: object) -> dict[str, str]:
    """Status label per language; unknown values fall back to the raw stored value."""
    raw = _plain(value)
    labels = _STATUS_LABELS.get(kind, {}).get(str(raw))
    if labels is None:
        text = "" if raw is None else str(raw)
        return tr(text, text, text)
    return tr(*labels)


def record_patient_registered(db: Session, *, patient, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    patient_name = f"{patient.first_name} {patient.last_name}"
    service.safe_emit_activity(
        event_type="patient.registration",
        priority="info",
        category="clinical",
        source_module="patients",
        source_entity_type="patient",
        source_entity_id=patient.id,
        title_i18n=tr("Patient registered", "Pasiyent qeydiyyata alındı", "Пациент зарегистрирован"),
        description_i18n=tr(
            f"{patient_name} registered with MRN {patient.medical_record_number}.",
            f"{patient_name} MRN {patient.medical_record_number} ilə qeydiyyata alındı.",
            f"{patient_name} зарегистрирован с MRN {patient.medical_record_number}.",
        ),
        actor_id=actor_id,
        patient_id=patient.id,
        metadata_json={"mrn": patient.medical_record_number},
    )
    service.safe_emit_notification(
        event_type="patient.registration",
        priority="info",
        category="clinical",
        source_module="patients",
        source_entity_type="patient",
        source_entity_id=patient.id,
        title_i18n=tr("New patient registered", "Yeni pasiyent qeydiyyata alındı", "Новый пациент зарегистрирован"),
        message_i18n=tr(
            f"{patient_name} is now active in the patient registry.",
            f"{patient_name} pasiyent reyestrində aktivdir.",
            f"{patient_name} теперь активен в реестре пациентов.",
        ),
        patient_id=patient.id,
        target_roles=[UserRole.receptionist],
        created_by_id=actor_id,
        metadata_json={"mrn": patient.medical_record_number},
    )


def record_patient_check_in(db: Session, *, visit, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    visit_label = getattr(visit, "encounter_number", None)
    activity_description = (
        tr(
            f"Encounter {visit_label} checked in.",
            f"{visit_label} qəbulu başladı.",
            f"Прием {visit_label} отмечен.",
        )
        if visit_label
        else tr("Encounter checked in.", "Qəbul başladı.", "Прием отмечен.")
    )
    notification_message = (
        tr(
            f"Encounter {visit_label} is ready for clinical workflow.",
            f"{visit_label} klinik iş axınını gözləyir.",
            f"Прием {visit_label} готов к клиническому процессу.",
        )
        if visit_label
        else tr(
            "This visit is ready for clinical workflow.",
            "Bu qəbul klinik iş axınını gözləyir.",
            "Этот прием готов к клиническому процессу.",
        )
    )
    service.safe_emit_activity(
        event_type="visit.check_in",
        priority="info",
        category="clinical",
        source_module="visits",
        source_entity_type="visit",
        source_entity_id=visit.id,
        title_i18n=tr("Patient checked in", "Pasiyent qəbul olundu", "Пациент отмечен на приеме"),
        description_i18n=activity_description,
        actor_id=actor_id,
        patient_id=visit.patient_id,
        department_id=visit.department_id,
        metadata_json={"status": _plain(visit.status)},
    )
    service.safe_emit_notification(
        event_type="visit.check_in",
        priority="info",
        category="clinical",
        source_module="visits",
        source_entity_type="visit",
        source_entity_id=visit.id,
        title_i18n=tr("Patient checked in", "Pasiyent qəbul olundu", "Пациент отмечен на приеме"),
        message_i18n=notification_message,
        patient_id=visit.patient_id,
        department_id=visit.department_id,
        target_user_id=visit.attending_doctor_id,
        target_department_id=visit.department_id,
        created_by_id=actor_id,
        metadata_json={"status": _plain(visit.status)},
    )


def record_appointment_change(db: Session, *, appointment, actor_id: Optional[UUID], action: str) -> None:
    service = NotificationService(db)
    status = _status("appointment", appointment.status)
    service.safe_emit_activity(
        event_type=f"appointment.{action}",
        priority="info",
        category="scheduling",
        source_module="appointments",
        source_entity_type="appointment",
        source_entity_id=appointment.id,
        title_i18n=tr("Appointment updated", "Görüş yeniləndi", "Запись обновлена"),
        description_i18n=tr(
            f"Appointment status is {status['en']}.",
            f"Görüşün statusu: {status['az']}.",
            f"Статус записи: {status['ru']}.",
        ),
        actor_id=actor_id,
        patient_id=appointment.patient_id,
        department_id=appointment.department_id,
        metadata_json={"status": _plain(appointment.status)},
    )
    service.safe_emit_notification(
        event_type=f"appointment.{action}",
        priority="info",
        category="scheduling",
        source_module="appointments",
        source_entity_type="appointment",
        source_entity_id=appointment.id,
        title_i18n=tr("Appointment changed", "Görüş dəyişdi", "Запись изменена"),
        message_i18n=tr(
            f"Appointment status is now {status['en']}.",
            f"Görüşün statusu indi: {status['az']}.",
            f"Теперь статус записи: {status['ru']}.",
        ),
        patient_id=appointment.patient_id,
        department_id=appointment.department_id,
        target_user_id=appointment.doctor_id,
        target_roles=[UserRole.receptionist],
        created_by_id=actor_id,
        metadata_json={"status": _plain(appointment.status)},
    )


def record_lab_critical_result(db: Session, *, order, result, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    test_name = result.order_test.test_name if result.order_test else "Lab result"
    value = f"{result.value} {result.order_test.unit or ''}".strip() if result.order_test else result.value
    service.safe_emit_activity(
        event_type="lab.critical_result",
        priority="critical",
        category="clinical",
        source_module="laboratory",
        source_entity_type="lab_result",
        source_entity_id=result.id,
        title_i18n=tr("Critical lab result", "Kritik laborator nəticə", "Критический лабораторный результат"),
        description_i18n=tr(
            f"{test_name} resulted {value} on order {order.order_number}.",
            f"{order.order_number} sifarişində {test_name}: {value}.",
            f"{test_name}: {value} по заказу {order.order_number}.",
        ),
        actor_id=actor_id,
        patient_id=order.patient_id,
        department_id=order.department_id,
        metadata_json={"order_number": order.order_number, "flag": result.flag},
    )
    service.safe_emit_notification(
        event_type="lab.critical_result",
        priority="critical",
        category="clinical",
        source_module="laboratory",
        source_entity_type="lab_result",
        source_entity_id=result.id,
        title_i18n=tr("Critical lab result", "Kritik laborator nəticə", "Критический лабораторный результат"),
        message_i18n=tr(
            f"{test_name} is {value}. Acknowledgement is required.",
            f"{test_name} nəticəsi: {value}. Təsdiq tələb olunur.",
            f"{test_name}: {value}. Требуется подтверждение.",
        ),
        patient_id=order.patient_id,
        department_id=order.department_id,
        target_user_id=order.ordering_provider_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.lab_technician],
        created_by_id=actor_id,
        metadata_json={"order_number": order.order_number, "flag": result.flag},
    )


def record_imaging_critical_finding(db: Session, *, order, finding, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    severity = _status("finding_severity", finding.severity)
    service.safe_emit_activity(
        event_type="imaging.critical_finding",
        priority="critical",
        category="clinical",
        source_module="imaging",
        source_entity_type="imaging_critical_finding",
        source_entity_id=finding.id,
        title_i18n=tr("Critical imaging finding", "Kritik görüntüləmə tapıntısı", "Критическая находка визуализации"),
        description_i18n=tr(
            f"{severity['en']} finding recorded on order {order.order_number}.",
            f"{order.order_number} sifarişində {severity['az']} tapıntı qeydə alındı.",
            f"Находка ({severity['ru']}) внесена по заказу {order.order_number}.",
        ),
        actor_id=actor_id,
        patient_id=order.patient_id,
        department_id=order.department_id,
        metadata_json={"severity": finding.severity, "order_number": order.order_number},
    )
    service.safe_emit_notification(
        event_type="imaging.critical_finding",
        priority="critical",
        category="clinical",
        source_module="imaging",
        source_entity_type="imaging_critical_finding",
        source_entity_id=finding.id,
        title_i18n=tr("Critical imaging finding", "Kritik görüntüləmə tapıntısı", "Критическая находка визуализации"),
        message_i18n=tr(
            f"Critical finding recorded for imaging order {order.order_number}.",
            f"{order.order_number} görüntüləmə sifarişi üçün kritik tapıntı var.",
            f"Критическая находка внесена для заказа {order.order_number}.",
        ),
        patient_id=order.patient_id,
        department_id=order.department_id,
        target_user_id=order.ordering_provider_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.radiology_technician, UserRole.radiologist],
        created_by_id=actor_id,
        metadata_json={"severity": finding.severity, "order_number": order.order_number},
    )


def record_medication_warning(db: Session, *, warning, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    priority = "critical" if warning.severity == "critical" else "warning"
    service.safe_emit_activity(
        event_type="pharmacy.medication_warning",
        priority=priority,
        category="clinical",
        source_module="pharmacy",
        source_entity_type="pharmacy_medication_warning",
        source_entity_id=warning.id,
        title_i18n=tr("Medication warning", "Dərman xəbərdarlığı", "Предупреждение по лекарству"),
        description_i18n=tr(warning.message, warning.message, warning.message),
        actor_id=actor_id,
        patient_id=warning.patient_id,
        metadata_json={"warning_type": warning.warning_type, "severity": warning.severity},
    )
    service.safe_emit_notification(
        event_type="pharmacy.medication_warning",
        priority=priority,
        category="clinical",
        source_module="pharmacy",
        source_entity_type="pharmacy_medication_warning",
        source_entity_id=warning.id,
        title_i18n=tr("Medication warning", "Dərman xəbərdarlığı", "Предупреждение по лекарству"),
        message_i18n=tr(warning.message, warning.message, warning.message),
        patient_id=warning.patient_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.pharmacist],
        created_by_id=actor_id,
        metadata_json={"warning_type": warning.warning_type, "severity": warning.severity},
    )


def record_claim_update(db: Session, *, claim, actor_id: Optional[UUID], action: str) -> None:
    service = NotificationService(db)
    priority = "warning" if claim.status == "denied" else "info"
    status = _status("claim", claim.status)
    service.safe_emit_activity(
        event_type=f"claim.{action}",
        priority=priority,
        category="revenue",
        source_module="insurance",
        source_entity_type="insurance_claim",
        source_entity_id=claim.id,
        title_i18n=tr("Claim updated", "Sorğu yeniləndi", "Страховое требование обновлено"),
        description_i18n=tr(
            f"Claim {claim.claim_number} status is {status['en']}.",
            f"{claim.claim_number} sorğusunun statusu: {status['az']}.",
            f"Статус требования {claim.claim_number}: {status['ru']}.",
        ),
        actor_id=actor_id,
        patient_id=claim.patient_id,
        metadata_json={"claim_number": claim.claim_number, "status": _plain(claim.status)},
    )
    service.safe_emit_notification(
        event_type=f"claim.{action}",
        priority=priority,
        category="revenue",
        source_module="insurance",
        source_entity_type="insurance_claim",
        source_entity_id=claim.id,
        title_i18n=tr("Claim status changed", "Sorğunun statusu dəyişdi", "Статус требования изменен"),
        message_i18n=tr(
            f"Claim {claim.claim_number} is now {status['en']}.",
            f"{claim.claim_number} sorğusunun statusu indi: {status['az']}.",
            f"Статус требования {claim.claim_number} теперь: {status['ru']}.",
        ),
        patient_id=claim.patient_id,
        target_roles=[UserRole.finance_staff, UserRole.billing_officer, UserRole.insurance_officer],
        created_by_id=actor_id,
        metadata_json={"claim_number": claim.claim_number, "status": _plain(claim.status)},
    )


def record_billing_update(db: Session, *, invoice, actor_id: Optional[UUID], action: str) -> None:
    service = NotificationService(db)
    status = _status("invoice", invoice.status)
    service.safe_emit_activity(
        event_type=f"billing.{action}",
        priority="info" if invoice.status != "voided" else "warning",
        category="revenue",
        source_module="billing",
        source_entity_type="billing_invoice",
        source_entity_id=invoice.id,
        title_i18n=tr("Billing updated", "Hesablaşma yeniləndi", "Биллинг обновлен"),
        description_i18n=tr(
            f"Invoice {invoice.invoice_number} status is {status['en']}.",
            f"{invoice.invoice_number} fakturasının statusu: {status['az']}.",
            f"Статус счета {invoice.invoice_number}: {status['ru']}.",
        ),
        actor_id=actor_id,
        patient_id=invoice.patient_id,
        metadata_json={"invoice_number": invoice.invoice_number, "status": _plain(invoice.status)},
    )
    service.safe_emit_notification(
        event_type=f"billing.{action}",
        priority="info" if invoice.status != "voided" else "warning",
        category="revenue",
        source_module="billing",
        source_entity_type="billing_invoice",
        source_entity_id=invoice.id,
        title_i18n=tr("Billing status changed", "Hesablaşma statusu dəyişdi", "Статус биллинга изменен"),
        message_i18n=tr(
            f"Invoice {invoice.invoice_number} is now {status['en']}.",
            f"{invoice.invoice_number} fakturasının statusu indi: {status['az']}.",
            f"Статус счета {invoice.invoice_number} теперь: {status['ru']}.",
        ),
        patient_id=invoice.patient_id,
        target_roles=[UserRole.finance_staff, UserRole.billing_officer],
        created_by_id=actor_id,
        metadata_json={"invoice_number": invoice.invoice_number, "status": _plain(invoice.status)},
    )


def record_inventory_low_stock(
    db: Session,
    *,
    item,
    current_stock: Decimal,
    threshold: Decimal,
    actor_id: Optional[UUID],
) -> None:
    service = NotificationService(db)
    priority = "critical" if current_stock <= 0 else "warning"
    event_type = "inventory.emergency_shortage" if priority == "critical" else "inventory.low_stock"
    service.safe_emit_activity(
        event_type=event_type,
        priority=priority,
        category="inventory",
        source_module="inventory",
        source_entity_type="inventory_item",
        source_entity_id=item.id,
        title_i18n=tr("Inventory low stock", "Anbar qalığı azdır", "Низкий остаток склада"),
        description_i18n=tr(
            f"{item.name} stock is {current_stock} at or below threshold {threshold}.",
            f"{item.name} qalığı: {current_stock}; hədd: {threshold}.",
            f"Остаток {item.name}: {current_stock}; порог {threshold}.",
        ),
        actor_id=actor_id,
        metadata_json={"item_code": item.item_code, "current_stock": str(current_stock), "threshold": str(threshold)},
    )
    service.safe_emit_notification(
        event_type=event_type,
        priority=priority,
        category="inventory",
        source_module="inventory",
        source_entity_type="inventory_item",
        source_entity_id=item.id,
        title_i18n=tr("Inventory emergency shortage" if priority == "critical" else "Inventory low stock", "Anbar xəbərdarlığı", "Предупреждение склада"),
        message_i18n=tr(
            f"{item.name} is at {current_stock}; reorder threshold is {threshold}.",
            f"{item.name}: {current_stock}; yenidən sifariş həddi: {threshold}.",
            f"{item.name}: {current_stock}; порог заказа {threshold}.",
        ),
        target_roles=[UserRole.inventory_manager],
        created_by_id=actor_id,
        dedupe_key=f"{event_type}:{item.id}",
        metadata_json={"item_code": item.item_code, "current_stock": str(current_stock), "threshold": str(threshold)},
    )


def record_inventory_transfer_update(db: Session, *, transfer, actor_id: Optional[UUID], action: str) -> None:
    service = NotificationService(db)
    item_name = transfer.item.name if getattr(transfer, "item", None) else "Inventory item"
    from_name = transfer.from_location.name if getattr(transfer, "from_location", None) else "source depot"
    to_name = transfer.to_location.name if getattr(transfer, "to_location", None) else "receiving depot"
    priority = "warning" if action in {"requested", "reject", "cancel"} else "info"
    if action == "complete":
        priority = "info"
    title = {
        "created": tr("Stock transfer drafted", "Stok transferinin qaralaması yaradıldı", "Создан черновик перемещения"),
        "requested": tr("Stock transfer requested", "Stok transferi tələb edildi", "Запрошено перемещение запасов"),
        "approve": tr("Stock transfer approved", "Stok transferi təsdiqləndi", "Перемещение запасов одобрено"),
        "reject": tr("Stock transfer rejected", "Stok transferi rədd edildi", "Перемещение запасов отклонено"),
        "dispatch": tr("Stock transfer in transit", "Stok transferi yoldadır", "Перемещение запасов в пути"),
        "complete": tr("Stock transfer completed", "Stok transferi tamamlandı", "Перемещение запасов завершено"),
        "cancel": tr("Stock transfer cancelled", "Stok transferi ləğv edildi", "Перемещение запасов отменено"),
    }.get(action, tr("Stock transfer updated", "Stok transferi yeniləndi", "Перемещение запасов обновлено"))
    status = _status("transfer", transfer.status)
    service.safe_emit_activity(
        event_type=f"inventory.transfer.{action}",
        priority=priority,
        category="inventory",
        source_module="inventory",
        source_entity_type="inventory_stock_transfer",
        source_entity_id=transfer.id,
        title_i18n=title,
        description_i18n=tr(
            f"{transfer.transfer_number}: {item_name} {transfer.quantity} from {from_name} to {to_name}.",
            f"{transfer.transfer_number}: {item_name} {transfer.quantity} {from_name} -> {to_name}.",
            f"{transfer.transfer_number}: {item_name} {transfer.quantity} из {from_name} в {to_name}.",
        ),
        actor_id=actor_id,
        department_id=transfer.to_location.department_id if getattr(transfer, "to_location", None) else None,
        metadata_json={
            "transfer_number": transfer.transfer_number,
            "status": _plain(transfer.status),
            "from_location_id": str(transfer.from_location_id),
            "to_location_id": str(transfer.to_location_id),
            "item_id": str(transfer.item_id),
            "quantity": str(transfer.quantity),
        },
    )
    service.safe_emit_notification(
        event_type=f"inventory.transfer.{action}",
        priority=priority,
        category="inventory",
        source_module="inventory",
        source_entity_type="inventory_stock_transfer",
        source_entity_id=transfer.id,
        title_i18n=title,
        message_i18n=tr(
            f"{item_name} transfer {transfer.transfer_number} is {status['en']}.",
            f"{item_name} transferi {transfer.transfer_number}: {status['az']}.",
            f"Перемещение {item_name} {transfer.transfer_number}: {status['ru']}.",
        ),
        target_roles=[UserRole.inventory_manager, UserRole.pharmacist],
        target_department_id=transfer.to_location.department_id if getattr(transfer, "to_location", None) else None,
        created_by_id=actor_id,
        metadata_json={
            "transfer_number": transfer.transfer_number,
            "status": _plain(transfer.status),
            "from_location_id": str(transfer.from_location_id),
            "to_location_id": str(transfer.to_location_id),
        },
    )


def record_inpatient_admission(db: Session, *, admission, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    patient_name = (
        f"{admission.patient.first_name} {admission.patient.last_name}"
        if getattr(admission, "patient", None)
        else "Inpatient"
    )
    ward_name = admission.current_ward.name if getattr(admission, "current_ward", None) else "ward pending"
    priority = "warning" if admission.status == "pending" else "info"
    status = _status("admission", admission.status)
    service.safe_emit_activity(
        event_type="inpatient.admission",
        priority=priority,
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient admission", "Stasionar qəbul", "Госпитализация"),
        description_i18n=tr(
            f"{patient_name} admission {admission.admission_number} is {status['en']} in {ward_name}.",
            f"{patient_name} stasionar qəbulu {admission.admission_number}: {status['az']}, {ward_name}.",
            f"Госпитализация {patient_name} {admission.admission_number}: {status['ru']}, {ward_name}.",
        ),
        actor_id=actor_id,
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        metadata_json={"admission_number": admission.admission_number, "status": _plain(admission.status)},
    )
    service.safe_emit_notification(
        event_type="inpatient.admission",
        priority=priority,
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient admission", "Stasionar qəbul", "Госпитализация"),
        message_i18n=tr(
            f"{patient_name} is {status['en']} for inpatient care.",
            f"{patient_name} — stasionar müalicə: {status['az']}.",
            f"{patient_name}: статус госпитализации — {status['ru']}.",
        ),
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        target_user_id=admission.attending_physician_id,
        target_department_id=admission.department_id,
        target_roles=[UserRole.nurse, UserRole.receptionist, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"admission_number": admission.admission_number, "status": _plain(admission.status)},
    )


def record_inpatient_transfer(db: Session, *, admission, actor_id: Optional[UUID], movement_type: str) -> None:
    service = NotificationService(db)
    ward_name = admission.current_ward.name if getattr(admission, "current_ward", None) else "new ward"
    service.safe_emit_activity(
        event_type=f"inpatient.{movement_type}",
        priority="warning" if movement_type in {"ward_transfer", "icu_escalation"} else "info",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient transfer", "Stasionar daxilində köçürmə", "Перевод стационара"),
        description_i18n=tr(
            f"{admission.admission_number} moved to {ward_name}.",
            f"{admission.admission_number} {ward_name} bölməsinə keçirildi.",
            f"{admission.admission_number} переведен в {ward_name}.",
        ),
        actor_id=actor_id,
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        metadata_json={"admission_number": admission.admission_number, "movement_type": movement_type},
    )
    service.safe_emit_notification(
        event_type=f"inpatient.{movement_type}",
        priority="warning" if movement_type in {"ward_transfer", "icu_escalation"} else "info",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient transfer", "Stasionar daxilində köçürmə", "Перевод стационара"),
        message_i18n=tr(
            f"Admission {admission.admission_number} moved to {ward_name}.",
            f"{admission.admission_number} {ward_name} bölməsinə keçirildi.",
            f"Госпитализация {admission.admission_number} переведена в {ward_name}.",
        ),
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        target_user_id=admission.attending_physician_id,
        target_department_id=admission.department_id,
        target_roles=[UserRole.nurse, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"admission_number": admission.admission_number, "movement_type": movement_type},
    )


def record_inpatient_discharge(db: Session, *, admission, actor_id: Optional[UUID], deceased: bool = False) -> None:
    service = NotificationService(db)
    title = (
        tr("Inpatient deceased", "Stasionar pasiyent vəfat edib", "Пациент стационара скончался")
        if deceased
        else tr("Inpatient discharged", "Stasionar pasiyent evə yazıldı", "Пациент стационара выписан")
    )
    status = _status("admission", admission.status)
    service.safe_emit_activity(
        event_type="inpatient.deceased" if deceased else "inpatient.discharge",
        priority="critical" if deceased else "info",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=title,
        description_i18n=tr(
            f"Admission {admission.admission_number} is {status['en']}.",
            f"{admission.admission_number} statusu: {status['az']}.",
            f"Статус {admission.admission_number}: {status['ru']}.",
        ),
        actor_id=actor_id,
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        metadata_json={"admission_number": admission.admission_number, "status": _plain(admission.status)},
    )
    service.safe_emit_notification(
        event_type="inpatient.deceased" if deceased else "inpatient.discharge",
        priority="critical" if deceased else "info",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=title,
        message_i18n=tr(
            f"Admission {admission.admission_number} is {status['en']}.",
            f"{admission.admission_number} statusu: {status['az']}.",
            f"Статус {admission.admission_number}: {status['ru']}.",
        ),
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.receptionist, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"admission_number": admission.admission_number, "status": _plain(admission.status)},
    )


def record_inpatient_icu_escalation(db: Session, *, admission, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="inpatient.icu_escalation",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("ICU escalation", "Reanimasiyaya keçirilmə", "Перевод в ОИТ"),
        description_i18n=tr(
            f"Admission {admission.admission_number} escalated to ICU.",
            f"{admission.admission_number} reanimasiya şöbəsinə keçirildi.",
            f"Госпитализация {admission.admission_number} переведена в ОИТ.",
        ),
        actor_id=actor_id,
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        metadata_json={"admission_number": admission.admission_number},
    )
    service.safe_emit_notification(
        event_type="inpatient.icu_escalation",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("ICU escalation", "Reanimasiyaya keçirilmə", "Перевод в ОИТ"),
        message_i18n=tr(
            f"Admission {admission.admission_number} requires ICU oversight.",
            f"{admission.admission_number} reanimasiya nəzarəti tələb edir.",
            f"Госпитализация {admission.admission_number} требует наблюдения ОИТ.",
        ),
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        target_user_id=admission.attending_physician_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"admission_number": admission.admission_number},
    )


def record_inpatient_bed_shortage(db: Session, *, ward, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="inpatient.bed_shortage",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_ward",
        source_entity_id=ward.id,
        title_i18n=tr("Bed shortage", "Çarpayı çatışmır", "Нехватка коек"),
        description_i18n=tr(
            f"{ward.name} has no available beds.",
            f"{ward.name} bölməsində boş çarpayı yoxdur.",
            f"В отделении {ward.name} нет свободных коек.",
        ),
        actor_id=actor_id,
        department_id=ward.department_id,
        metadata_json={"ward_id": str(ward.id), "ward_code": ward.code},
    )
    service.safe_emit_notification(
        event_type="inpatient.bed_shortage",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_ward",
        source_entity_id=ward.id,
        title_i18n=tr("Bed shortage", "Çarpayı çatışmır", "Нехватка коек"),
        message_i18n=tr(
            f"{ward.name} has no available beds.",
            f"{ward.name} bölməsində boş çarpayı yoxdur.",
            f"В отделении {ward.name} нет свободных коек.",
        ),
        department_id=ward.department_id,
        target_department_id=ward.department_id,
        target_roles=[UserRole.admin, UserRole.nurse, UserRole.receptionist, UserRole.department_manager],
        created_by_id=actor_id,
        dedupe_key=f"inpatient.bed_shortage:{ward.id}",
        metadata_json={"ward_id": str(ward.id), "ward_code": ward.code},
    )


def record_inpatient_critical_alert(db: Session, *, admission, actor_id: Optional[UUID], reason: str) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="inpatient.critical_alert",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient critical alert", "Stasionar kritik xəbərdarlıq", "Критическое предупреждение стационара"),
        description_i18n=tr(reason, reason, reason),
        actor_id=actor_id,
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        metadata_json={"admission_number": admission.admission_number, "reason": reason},
    )
    service.safe_emit_notification(
        event_type="inpatient.critical_alert",
        priority="critical",
        category="clinical",
        source_module="inpatient",
        source_entity_type="inpatient_admission",
        source_entity_id=admission.id,
        title_i18n=tr("Inpatient critical alert", "Stasionar kritik xəbərdarlıq", "Критическое предупреждение стационара"),
        message_i18n=tr(reason, reason, reason),
        patient_id=admission.patient_id,
        department_id=admission.department_id,
        target_user_id=admission.attending_physician_id,
        target_department_id=admission.department_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"admission_number": admission.admission_number, "reason": reason},
    )


def record_clinical_critical_note(db: Session, *, note, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="clinical.critical_note",
        priority="critical",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_note",
        source_entity_id=note.id,
        title_i18n=tr("Critical note update", "Kritik qeyd yeniləndi", "Критическое обновление заметки"),
        description_i18n=tr(note.title, note.title, note.title),
        actor_id=actor_id,
        patient_id=note.patient_id,
        department_id=getattr(getattr(note, "admission", None), "department_id", None),
        metadata_json={"note_number": note.note_number, "note_type": note.note_type},
    )
    service.safe_emit_notification(
        event_type="clinical.critical_note",
        priority="critical",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_note",
        source_entity_id=note.id,
        title_i18n=tr("Critical note update", "Kritik qeyd yeniləndi", "Критическое обновление заметки"),
        message_i18n=tr(
            f"{note.title} requires clinical review.",
            f"{note.title} klinik baxış tələb edir.",
            f"{note.title} требует клинического просмотра.",
        ),
        patient_id=note.patient_id,
        target_user_id=getattr(getattr(note, "admission", None), "attending_physician_id", None),
        target_roles=[UserRole.doctor, UserRole.nurse],
        created_by_id=actor_id,
        metadata_json={"note_number": note.note_number, "note_type": note.note_type},
    )


def record_clinical_new_order(db: Session, *, order, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="clinical.order_created",
        priority="warning" if order.priority in {"urgent", "stat"} else "info",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_order",
        source_entity_id=order.id,
        title_i18n=tr("New physician order", "Yeni həkim təyinatı", "Новое врачебное назначение"),
        description_i18n=tr(
            f"{order.order_number}: {order.title}.",
            f"{order.order_number}: {order.title}.",
            f"{order.order_number}: {order.title}.",
        ),
        actor_id=actor_id,
        patient_id=order.patient_id,
        department_id=order.target_department_id,
        metadata_json={"order_number": order.order_number, "order_type": order.order_type, "priority": order.priority},
    )
    service.safe_emit_notification(
        event_type="clinical.order_created",
        priority="warning" if order.priority in {"urgent", "stat"} else "info",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_order",
        source_entity_id=order.id,
        title_i18n=tr("New physician order", "Yeni həkim təyinatı", "Новое врачебное назначение"),
        message_i18n=tr(
            f"{order.title} is waiting for acknowledgement.",
            f"{order.title} təsdiq gözləyir.",
            f"{order.title} ожидает подтверждения.",
        ),
        patient_id=order.patient_id,
        department_id=order.target_department_id,
        target_user_id=order.assigned_to_id,
        target_department_id=order.target_department_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.pharmacist, UserRole.lab_technician, UserRole.radiology_technician],
        created_by_id=actor_id,
        metadata_json={"order_number": order.order_number, "order_type": order.order_type, "priority": order.priority},
    )


def record_clinical_consult_request(db: Session, *, order, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="clinical.consult_request",
        priority="warning",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_order",
        source_entity_id=order.id,
        title_i18n=tr("Consult requested", "Konsultasiya istənildi", "Запрошена консультация"),
        description_i18n=tr(order.title, order.title, order.title),
        actor_id=actor_id,
        patient_id=order.patient_id,
        department_id=order.target_department_id,
        metadata_json={"order_number": order.order_number},
    )
    service.safe_emit_notification(
        event_type="clinical.consult_request",
        priority="warning",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_order",
        source_entity_id=order.id,
        title_i18n=tr("Consult requested", "Konsultasiya istənildi", "Запрошена консультация"),
        message_i18n=tr(
            f"Consult request {order.order_number} is open.",
            f"{order.order_number} konsultasiya sorğusu açıqdır.",
            f"Запрос консультации {order.order_number} открыт.",
        ),
        patient_id=order.patient_id,
        department_id=order.target_department_id,
        target_user_id=order.assigned_to_id,
        target_department_id=order.target_department_id,
        target_roles=[UserRole.doctor],
        created_by_id=actor_id,
        metadata_json={"order_number": order.order_number},
    )


def record_clinical_discharge_planning(db: Session, *, summary, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    disposition = _status("disposition", summary.disposition)
    service.safe_emit_activity(
        event_type="clinical.discharge_planning",
        priority="info",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_discharge_summary",
        source_entity_id=summary.id,
        title_i18n=tr("Discharge planning", "Evə yazılma planı", "Планирование выписки"),
        description_i18n=tr(
            f"Disposition: {disposition['en']}.",
            f"Yekun istiqamət: {disposition['az']}.",
            f"Направление: {disposition['ru']}.",
        ),
        actor_id=actor_id,
        patient_id=summary.patient_id,
        metadata_json={"disposition": summary.disposition, "status": summary.status},
    )
    service.safe_emit_notification(
        event_type="clinical.discharge_planning",
        priority="info",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_discharge_summary",
        source_entity_id=summary.id,
        title_i18n=tr("Discharge planning", "Evə yazılma planı", "Планирование выписки"),
        message_i18n=tr(
            "Discharge summary is being prepared.",
            "Evə yazılma xülasəsi hazırlanır.",
            "Готовится выписной эпикриз.",
        ),
        patient_id=summary.patient_id,
        target_roles=[UserRole.doctor, UserRole.nurse, UserRole.department_manager],
        created_by_id=actor_id,
        metadata_json={"disposition": summary.disposition, "status": summary.status},
    )


def record_clinical_unsigned_note(db: Session, *, note, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_notification(
        event_type="clinical.unsigned_note",
        priority="warning",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_note",
        source_entity_id=note.id,
        title_i18n=tr("Unsigned note", "İmzalanmamış qeyd", "Неподписанная заметка"),
        message_i18n=tr(
            f"{note.title} remains unsigned.",
            f"{note.title} hələ imzalanmayıb.",
            f"{note.title} еще не подписана.",
        ),
        patient_id=note.patient_id,
        target_user_id=note.author_id,
        target_roles=[UserRole.doctor, UserRole.nurse],
        created_by_id=actor_id,
        dedupe_key=f"clinical.unsigned_note:{note.id}",
        metadata_json={"note_number": note.note_number, "note_type": note.note_type},
    )


def record_clinical_amended_note(db: Session, *, note, actor_id: Optional[UUID]) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type="clinical.note_amended",
        priority="warning",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_note",
        source_entity_id=note.id,
        title_i18n=tr("Note amended", "Qeydə düzəliş edildi", "Заметка изменена"),
        description_i18n=tr(note.title, note.title, note.title),
        actor_id=actor_id,
        patient_id=note.patient_id,
        metadata_json={"note_number": note.note_number, "note_type": note.note_type},
    )
    service.safe_emit_notification(
        event_type="clinical.note_amended",
        priority="warning",
        category="clinical",
        source_module="clinical",
        source_entity_type="clinical_note",
        source_entity_id=note.id,
        title_i18n=tr("Note amended", "Qeydə düzəliş edildi", "Заметка изменена"),
        message_i18n=tr(
            f"{note.title} has a signed amendment/addendum.",
            f"{note.title} üçün imzalı düzəliş/əlavə var.",
            f"В {note.title} есть подписанное изменение/дополнение.",
        ),
        patient_id=note.patient_id,
        target_user_id=note.author_id,
        target_roles=[UserRole.doctor, UserRole.nurse],
        created_by_id=actor_id,
        metadata_json={"note_number": note.note_number, "note_type": note.note_type},
    )


def record_access_change(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id,
    actor_id: Optional[UUID],
    target_user_id: Optional[UUID] = None,
    metadata_json: Optional[dict] = None,
) -> None:
    service = NotificationService(db)
    service.safe_emit_activity(
        event_type=f"access.{action}",
        priority="warning",
        category="access",
        source_module="staff",
        source_entity_type=entity_type,
        source_entity_id=entity_id,
        title_i18n=tr("Access changed", "Giriş hüququ dəyişdi", "Доступ изменен"),
        description_i18n=tr(
            f"{entity_type} changed by access workflow.",
            f"{entity_type} giriş iş axını tərəfindən dəyişdirildi.",
            f"{entity_type} изменен процессом доступа.",
        ),
        actor_id=actor_id,
        metadata_json=metadata_json,
    )
    service.safe_emit_notification(
        event_type=f"access.{action}",
        priority="warning",
        category="access",
        source_module="staff",
        source_entity_type=entity_type,
        source_entity_id=entity_id,
        title_i18n=tr("Access changed", "Giriş hüququ dəyişdi", "Доступ изменен"),
        message_i18n=tr("Review the latest access change.", "Son giriş dəyişikliyini yoxlayın.", "Проверьте последнее изменение доступа."),
        target_user_id=target_user_id,
        target_roles=[UserRole.admin, UserRole.hr_staff],
        created_by_id=actor_id,
        metadata_json=metadata_json,
    )


def record_staff_status_change(
    db: Session,
    *,
    staff,
    old_status: Optional[str],
    actor_id: Optional[UUID],
) -> None:
    new_status = staff.status
    if old_status == new_status:
        return
    service = NotificationService(db)
    before = _status("staff", old_status or "unknown")
    after = _status("staff", new_status)
    service.safe_emit_activity(
        event_type="staff.status_changed",
        priority="warning" if new_status != "active" else "info",
        category="workforce",
        source_module="staff",
        source_entity_type="staff_profile",
        source_entity_id=staff.id,
        title_i18n=tr("Staff status changed", "Əməkdaşın statusu dəyişdi", "Статус сотрудника изменен"),
        description_i18n=tr(
            f"Staff profile moved from {before['en']} to {after['en']}.",
            f"Əməkdaşın statusu dəyişdi: {before['az']} → {after['az']}.",
            f"Статус сотрудника изменен: {before['ru']} → {after['ru']}.",
        ),
        actor_id=actor_id,
        department_id=staff.department_id,
        metadata_json={"old_status": old_status, "new_status": new_status, "staff_profile_id": str(staff.id)},
    )
