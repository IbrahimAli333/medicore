from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.billing.schemas import (
    BillingAuditEventRead,
    BillingDashboardRead,
    BillingInvoiceCreate,
    BillingInvoiceFromVisitCreate,
    BillingInvoiceRead,
    BillingInvoiceUpdate,
    BillingLineItemCreate,
    BillingLineItemUpdate,
    BillingPaymentCreate,
    BillingPaymentRead,
    BillingPaymentRefund,
    BillingVoidRequest,
    ClaimBillingSummaryRead,
    InvoiceStatus,
    PaymentStatus,
    PriceResolutionRead,
    ServiceCatalogItemCreate,
    ServiceCatalogItemRead,
    ServiceCatalogItemUpdate,
    TariffPlanCreate,
    TariffPlanRead,
    TariffPlanState,
    TariffPlanUpdate,
    TariffRateCreate,
    TariffRateRead,
    TariffRateState,
    TariffRateUpdate,
)
from app.modules.billing.service import BillingService
from app.modules.common.pagination import pagination_params

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/catalog-items", response_model=list[ServiceCatalogItemRead])
def list_catalog_items(
    active_only: bool = True,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).list_catalog_items(active_only=active_only)


@router.post("/catalog-items", response_model=ServiceCatalogItemRead, status_code=status.HTTP_201_CREATED)
def create_catalog_item(
    payload: ServiceCatalogItemCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_catalog_item(payload, current_user.id, request)


@router.patch("/catalog-items/{item_id}", response_model=ServiceCatalogItemRead)
def update_catalog_item(
    item_id: UUID,
    payload: ServiceCatalogItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).update_catalog_item(item_id, payload, current_user.id, request)


@router.get("/tariff-plans", response_model=list[TariffPlanRead])
def list_tariff_plans(
    state_filter: Optional[TariffPlanState] = Query(default=None, alias="state"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).list_tariff_plans(
        state_filter=state_filter.value if state_filter else None
    )


@router.post("/tariff-plans", response_model=TariffPlanRead, status_code=status.HTTP_201_CREATED)
def create_tariff_plan(
    payload: TariffPlanCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_tariff_plan(payload, current_user.id, request)


@router.patch("/tariff-plans/{plan_id}", response_model=TariffPlanRead)
def update_tariff_plan(
    plan_id: UUID,
    payload: TariffPlanUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).update_tariff_plan(plan_id, payload, current_user.id, request)


@router.post("/tariff-plans/{plan_id}/activate", response_model=TariffPlanRead)
def activate_tariff_plan(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.finance_manage)),
):
    return BillingService(db).activate_tariff_plan(plan_id, current_user.id, request)


@router.post("/tariff-plans/{plan_id}/retire", response_model=TariffPlanRead)
def retire_tariff_plan(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.finance_manage)),
):
    return BillingService(db).retire_tariff_plan(plan_id, current_user.id, request)


@router.get("/tariff-rates", response_model=list[TariffRateRead])
def list_tariff_rates(
    tariff_plan_id: Optional[UUID] = None,
    catalog_item_id: Optional[UUID] = None,
    state_filter: Optional[TariffRateState] = Query(default=None, alias="state"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).list_tariff_rates(
        tariff_plan_id=tariff_plan_id,
        catalog_item_id=catalog_item_id,
        state_filter=state_filter.value if state_filter else None,
    )


@router.post("/tariff-rates", response_model=TariffRateRead, status_code=status.HTTP_201_CREATED)
def create_tariff_rate(
    payload: TariffRateCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_tariff_rate(payload, current_user.id, request)


@router.patch("/tariff-rates/{rate_id}", response_model=TariffRateRead)
def update_tariff_rate(
    rate_id: UUID,
    payload: TariffRateUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).update_tariff_rate(rate_id, payload, current_user.id, request)


@router.post("/tariff-rates/{rate_id}/publish", response_model=TariffRateRead)
def publish_tariff_rate(
    rate_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.finance_manage)),
):
    return BillingService(db).publish_tariff_rate(rate_id, current_user.id, request)


@router.post("/tariff-rates/{rate_id}/retire", response_model=TariffRateRead)
def retire_tariff_rate(
    rate_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.finance_manage)),
):
    return BillingService(db).retire_tariff_rate(rate_id, current_user.id, request)


@router.get("/price-options", response_model=list[PriceResolutionRead])
def list_price_options(
    service_date: date,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).list_price_options(service_date=service_date)


@router.get("/resolve-price", response_model=PriceResolutionRead)
def resolve_price(
    catalog_item_id: UUID,
    tariff_plan_id: UUID,
    service_date: date,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).resolve_price(
        catalog_item_id=catalog_item_id,
        tariff_plan_id=tariff_plan_id,
        service_date=service_date,
        actor_id=current_user.id,
        request=request,
    )


@router.get("/dashboard", response_model=BillingDashboardRead)
def billing_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
) -> BillingDashboardRead:
    return BillingService(db).dashboard()


@router.get("/invoices", response_model=list[BillingInvoiceRead])
def list_invoices(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    insurance_claim_id: Optional[UUID] = None,
    status_filter: Optional[InvoiceStatus] = Query(default=None, alias="status"),
    has_balance: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    skip, limit = pagination
    return BillingService(db).list_invoices(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        insurance_claim_id=insurance_claim_id,
        status_filter=status_filter.value if status_filter else None,
        has_balance=has_balance,
    )


@router.post("/invoices", response_model=BillingInvoiceRead, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: BillingInvoiceCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_invoice(payload, current_user.id, request)


@router.post("/invoices/from-visit/{visit_id}", response_model=BillingInvoiceRead, status_code=status.HTTP_201_CREATED)
def create_invoice_from_visit(
    visit_id: UUID,
    payload: BillingInvoiceFromVisitCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_invoice_from_visit(visit_id, payload, current_user.id, request)


@router.get("/invoices/{invoice_id}", response_model=BillingInvoiceRead)
def read_invoice(
    invoice_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).get_invoice(invoice_id)


@router.patch("/invoices/{invoice_id}", response_model=BillingInvoiceRead)
def update_invoice(
    invoice_id: UUID,
    payload: BillingInvoiceUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).update_invoice(invoice_id, payload, current_user.id, request)


@router.post("/invoices/{invoice_id}/issue", response_model=BillingInvoiceRead)
def issue_invoice(
    invoice_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).issue_invoice(invoice_id, current_user.id, request)


@router.post("/invoices/{invoice_id}/void", response_model=BillingInvoiceRead)
def void_invoice(
    invoice_id: UUID,
    payload: BillingVoidRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).void_invoice(invoice_id, payload, current_user.id, request)


@router.post("/invoices/{invoice_id}/line-items", response_model=BillingInvoiceRead, status_code=status.HTTP_201_CREATED)
def create_line_item(
    invoice_id: UUID,
    payload: BillingLineItemCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).create_line_item(invoice_id, payload, current_user.id, request)


@router.patch("/line-items/{line_item_id}", response_model=BillingInvoiceRead)
def update_line_item(
    line_item_id: UUID,
    payload: BillingLineItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).update_line_item(line_item_id, payload, current_user.id, request)


@router.get("/payments", response_model=list[BillingPaymentRead])
def list_payments(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    invoice_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    status_filter: Optional[PaymentStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    skip, limit = pagination
    return BillingService(db).list_payments(
        skip=skip,
        limit=limit,
        q=q,
        invoice_id=invoice_id,
        patient_id=patient_id,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/invoices/{invoice_id}/payments", response_model=BillingInvoiceRead, status_code=status.HTTP_201_CREATED)
def record_payment(
    invoice_id: UUID,
    payload: BillingPaymentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).record_payment(invoice_id, payload, current_user.id, request)


@router.post("/payments/{payment_id}/void", response_model=BillingInvoiceRead)
def void_payment(
    payment_id: UUID,
    payload: BillingVoidRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).void_payment(payment_id, payload, current_user.id, request)


@router.post("/payments/{payment_id}/refund", response_model=BillingInvoiceRead)
def refund_payment(
    payment_id: UUID,
    payload: BillingPaymentRefund,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.billing_manage)),
):
    return BillingService(db).refund_payment(payment_id, payload, current_user.id, request)


@router.get("/claims/{claim_id}/summary", response_model=ClaimBillingSummaryRead)
def claim_billing_summary(
    claim_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    return BillingService(db).claim_summary(claim_id)


@router.get("/audit-events", response_model=list[BillingAuditEventRead])
def list_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[UUID] = None,
    invoice_id: Optional[UUID] = None,
    payment_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.billing_view)),
):
    skip, limit = pagination
    return BillingService(db).list_audit_events(
        skip=skip,
        limit=limit,
        entity_type=entity_type,
        entity_id=entity_id,
        patient_id=patient_id,
        invoice_id=invoice_id,
        payment_id=payment_id,
    )
