from fastapi import APIRouter

from app.api.v1.endpoints import audit_logs, auth, health, insurance_companies, me, patients, users
from app.modules.ai_assistant.router import router as ai_assistant_router
from app.modules.analytics.router import router as analytics_router
from app.modules.appointments.router import router as appointments_router
from app.modules.billing.router import router as billing_router
from app.modules.clinical.router import router as clinical_router
from app.modules.departments.router import router as departments_router
from app.modules.emergency.router import router as emergency_router
from app.modules.insurance.router import router as insurance_router
from app.modules.imaging.router import router as imaging_router
from app.modules.inpatient.router import router as inpatient_router
from app.modules.integrations.router import router as integrations_router
from app.modules.inventory.router import router as inventory_router
from app.modules.laboratory.router import router as laboratory_router
from app.modules.notifications.router import router as notifications_router
from app.modules.pharmacy.router import router as pharmacy_router
from app.modules.reception_search.router import router as reception_search_router
from app.modules.staff.router import router as staff_router
from app.modules.surgery.router import router as surgery_router
from app.modules.visits.router import router as visits_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(me.router)
api_router.include_router(users.router)
api_router.include_router(patients.router)
api_router.include_router(insurance_companies.router)
api_router.include_router(departments_router)
api_router.include_router(staff_router)
api_router.include_router(visits_router)
api_router.include_router(appointments_router)
api_router.include_router(reception_search_router)
api_router.include_router(emergency_router)
api_router.include_router(surgery_router)
api_router.include_router(ai_assistant_router)
api_router.include_router(insurance_router)
api_router.include_router(billing_router)
api_router.include_router(laboratory_router)
api_router.include_router(imaging_router)
api_router.include_router(inpatient_router)
api_router.include_router(integrations_router)
api_router.include_router(clinical_router)
api_router.include_router(pharmacy_router)
api_router.include_router(inventory_router)
api_router.include_router(notifications_router)
api_router.include_router(analytics_router)
api_router.include_router(audit_logs.router)
