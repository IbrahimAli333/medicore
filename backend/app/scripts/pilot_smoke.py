"""End-to-end smoke test of the pilot slice against a running API.

Walks the reception -> visit -> insurance -> billing path with the seeded
staff accounts, then checks the permission and session boundaries the pilot
relies on. Every record it creates is fictional and tagged SMOKE_TEST.

Needs the dev staff accounts (`make seed-dev-staff` or `make seed-synthetic-pilot`).
Standard library only, so it also runs inside the production image.

    python -m app.scripts.pilot_smoke --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

SMOKE_MARKER = "SMOKE_TEST"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
CSRF_COOKIE_NAME = "hms_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
DEFAULT_PASSWORD = "Staff123!"  # app.scripts.seed_staff.TEMPORARY_PASSWORD

RECEPTIONIST = "sofia.martinez@medicore.dev"
DOCTOR = "leila.karimova@medicore.dev"
INSURANCE_OFFICER = "ethan.patel@medicore.dev"
BILLING_OFFICER = "amara.johnson@medicore.dev"


class SmokeFailure(AssertionError):
    pass


@dataclass
class Response:
    status: int
    body: Any


class ApiSession:
    def __init__(self, base_url: str, timeout: float) -> None:
        self.api = base_url.rstrip("/") + "/api/v1"
        self.timeout = timeout
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def _csrf(self) -> str | None:
        return next((c.value for c in self.cookies if c.name == CSRF_COOKIE_NAME), None)

    def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        form: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        send_csrf: bool = True,
    ) -> Response:
        url = self.api + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"Accept": "application/json"}
        data: bytes | None = None
        if json_body is not None:
            data = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        elif form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        csrf = self._csrf()
        if send_csrf and csrf and method not in {"GET", "HEAD"}:
            headers[CSRF_HEADER_NAME] = csrf
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            status, raw = exc.code, exc.read()
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = raw.decode(errors="replace")
        return Response(status, body)

    def get(self, path: str, **kw: Any) -> Response:
        return self.request("GET", path, **kw)

    def post(self, path: str, body: Any = None, **kw: Any) -> Response:
        return self.request("POST", path, json_body=body if body is not None else {}, **kw)

    def patch(self, path: str, body: Any, **kw: Any) -> Response:
        return self.request("PATCH", path, json_body=body, **kw)


def expect(resp: Response, status: int | tuple[int, ...], what: str) -> Any:
    wanted = (status,) if isinstance(status, int) else status
    if resp.status not in wanted:
        detail = json.dumps(resp.body)[:400] if resp.body is not None else ""
        raise SmokeFailure(f"{what}: expected HTTP {'/'.join(map(str, wanted))}, got {resp.status} {detail}")
    return resp.body


def items(body: Any) -> list[dict[str, Any]]:
    return body["items"] if isinstance(body, dict) and "items" in body else body


@dataclass
class SmokeRun:
    base_url: str
    password: str
    timeout: float
    state: dict[str, Any] = field(default_factory=dict)
    results: list[tuple[str, bool, str]] = field(default_factory=list)

    def session(self) -> ApiSession:
        return ApiSession(self.base_url, self.timeout)

    def login(self, email: str) -> ApiSession:
        s = self.session()
        user = expect(
            s.request("POST", "/auth/login", form={"username": email, "password": self.password}),
            200,
            f"login {email}",
        )
        if user.get("must_change_password"):
            raise SmokeFailure(f"{email} must change password before the smoke run can use it")
        return s

    def step(self, name: str, fn: Callable[[], str | None]) -> bool:
        try:
            note = fn() or ""
        except SmokeFailure as exc:
            self.results.append((name, False, str(exc)))
            return False
        except Exception as exc:  # noqa: BLE001 - report unexpected errors as a failed step
            self.results.append((name, False, f"{type(exc).__name__}: {exc}"))
            return False
        self.results.append((name, True, note))
        return True


def run(base_url: str, password: str, timeout: float) -> SmokeRun:
    r = SmokeRun(base_url, password, timeout)
    st = r.state
    today = date.today()
    tag = uuid4().hex[:8].upper()

    def health() -> str:
        s = r.session()
        expect(s.get("/health"), 200, "health")
        expect(s.get("/health/db"), 200, "database health")
        return "api and database up"

    def anonymous_is_rejected() -> str:
        s = r.session()
        expect(s.get("/patients"), 401, "anonymous patient list")
        expect(s.get("/auth/me"), 401, "anonymous /auth/me")
        return "401 without a session"

    def bad_password_is_rejected() -> str:
        s = r.session()
        expect(
            s.request("POST", "/auth/login", form={"username": RECEPTIONIST, "password": "wrong-" + tag}),
            401,
            "login with wrong password",
        )
        return "401 on wrong password"

    def reception_login() -> str:
        st["reception"] = r.login(RECEPTIONIST)
        me = expect(st["reception"].get("/auth/me"), 200, "receptionist /auth/me")
        if me["role"] != "receptionist":
            raise SmokeFailure(f"expected receptionist role, got {me['role']}")
        hospitals = expect(st["reception"].get("/me/hospitals"), 200, "receptionist hospitals")
        if not hospitals:
            raise SmokeFailure("receptionist has no hospital membership")
        return f"{len(hospitals)} hospital(s)"

    def reference_data() -> str:
        s = st["reception"]
        departments = items(expect(s.get("/departments"), 200, "departments"))
        providers = items(expect(s.get("/insurance/providers"), 200, "insurance providers"))
        doctors = items(expect(s.get("/appointments/providers"), 200, "appointment providers"))
        if not departments or not providers or not doctors:
            raise SmokeFailure(
                f"missing reference data: {len(departments)} departments, "
                f"{len(providers)} insurers, {len(doctors)} doctors"
            )
        st["provider"] = providers[0]
        st["doctor"] = next((d for d in doctors if d.get("department_id")), doctors[0])
        return f"{len(departments)} departments, {len(providers)} insurers, {len(doctors)} doctors"

    def register_patient() -> str:
        s = st["reception"]
        patient = expect(
            s.post(
                "/patients",
                {
                    "first_name": "Smoke",
                    "last_name": f"Test {tag}",
                    "date_of_birth": "1990-05-17",
                    "gender": "female",
                    "phone": "+994 50 000 00 00",
                    "email": f"smoke-{tag.lower()}@example.com",
                    "notes": SMOKE_MARKER,
                    "insurance_provider_id": st["provider"]["id"],
                    "insurance_policy_number": f"SMK-{tag}",
                },
            ),
            201,
            "register patient",
        )
        st["patient"] = patient
        fetched = expect(s.get(f"/patients/{patient['id']}"), 200, "read patient back")
        if fetched["last_name"] != f"Test {tag}":
            raise SmokeFailure("patient read back with different data")
        return f"MRN {patient.get('medical_record_number')}"

    def edit_patient() -> str:
        s = st["reception"]
        pid = st["patient"]["id"]
        updated = expect(s.patch(f"/patients/{pid}", {"phone": "+994 55 111 11 11", "email": None}), 200, "edit patient")
        if updated["phone"] != "+994 55 111 11 11" or updated.get("email") is not None:
            raise SmokeFailure(f"edit not applied: phone={updated['phone']} email={updated.get('email')}")
        return "phone changed, email cleared"

    def reception_search() -> str:
        s = st["reception"]
        mrn = st["patient"].get("medical_record_number")
        found = items(expect(s.get("/reception/search", params={"q": f"Test {tag}"}), 200, "search by name"))
        if not any(row.get("patient_id") == st["patient"]["id"] for row in found):
            raise SmokeFailure("new patient not found by name")
        if mrn:
            found = items(expect(s.get("/reception/search", params={"q": mrn}), 200, "search by MRN"))
            if not any(row.get("patient_id") == st["patient"]["id"] for row in found):
                raise SmokeFailure("new patient not found by MRN")
        return "found by name and MRN"

    def book_appointment() -> str:
        s = st["reception"]
        doctor = st["doctor"]
        slot_day = today + timedelta(days=1)
        slots = expect(
            s.get("/appointments/slots", params={"doctor_id": doctor["id"], "date": slot_day.isoformat()}),
            200,
            "appointment slots",
        )
        slot_list = items(slots) if not (isinstance(slots, dict) and "slots" in slots) else slots["slots"]
        free = [x for x in slot_list if x.get("available", True)]
        when = (
            free[0].get("start") or free[0].get("appointment_datetime")
            if free
            else datetime.combine(slot_day, datetime.min.time(), timezone.utc).replace(hour=9).isoformat()
        )
        body: dict[str, Any] = {
            "patient_id": st["patient"]["id"],
            "doctor_id": doctor["id"],
            "appointment_datetime": when,
            "notes": SMOKE_MARKER,
        }
        if doctor.get("department_id"):
            body["department_id"] = doctor["department_id"]
        appt = expect(s.post("/appointments", body), 201, "book appointment")
        st["appointment"] = appt
        confirmed = expect(s.patch(f"/appointments/{appt['id']}", {"status": "confirmed"}), 200, "confirm appointment")
        if confirmed["status"] != "confirmed":
            raise SmokeFailure(f"appointment status is {confirmed['status']}")
        return f"{len(free)} free slot(s); booked {when}"

    def double_booking_rejected() -> str:
        s = st["reception"]
        appt = st["appointment"]
        clash = s.post(
            "/appointments",
            {
                "patient_id": st["patient"]["id"],
                "doctor_id": appt["doctor_id"],
                "appointment_datetime": appt["appointment_datetime"],
                "department_id": appt.get("department_id"),
            },
        )
        expect(clash, (400, 409, 422), "double-book the same doctor slot")
        return f"rejected with {clash.status}"

    def check_in_visit() -> str:
        s = st["reception"]
        appt = st["appointment"]
        body: dict[str, Any] = {
            "patient_id": st["patient"]["id"],
            "appointment_id": appt["id"],
            "reason_for_visit": f"{SMOKE_MARKER} consultation",
            "attending_doctor_id": appt["doctor_id"],
            "status": "checked_in",
        }
        if appt.get("department_id"):
            body["department_id"] = appt["department_id"]
        visit = expect(s.post("/visits", body), 201, "check patient in (create visit)")
        st["visit"] = visit
        return f"visit {visit['status']}"

    def reception_cannot_bill() -> str:
        s = st["reception"]
        expect(s.get("/billing/invoices"), 403, "receptionist listing invoices")
        expect(s.get("/billing/dashboard"), 403, "receptionist billing dashboard")
        return "403 on billing"

    def csrf_is_enforced() -> str:
        s = st["reception"]
        resp = s.request(
            "PATCH", f"/patients/{st['patient']['id']}", json_body={"notes": "no csrf"}, send_csrf=False
        )
        expect(resp, 403, "mutation without CSRF header")
        return "403 without CSRF header"

    def insurance_policy() -> str:
        s = st["insurance"] = r.login(INSURANCE_OFFICER)
        policy = expect(
            s.post(
                "/insurance/policies",
                {
                    "patient_id": st["patient"]["id"],
                    "provider_id": st["provider"]["id"],
                    "plan_name": f"{SMOKE_MARKER} plan",
                    "policy_number": f"SMK-{tag}",
                    "coverage_start": (today - timedelta(days=30)).isoformat(),
                    "coverage_end": (today + timedelta(days=335)).isoformat(),
                    "is_primary": True,
                    "status": "active",
                },
            ),
            201,
            "create policy",
        )
        st["policy"] = policy
        verified = expect(s.post(f"/insurance/policies/{policy['id']}/verify-eligibility"), 200, "verify eligibility")
        return f"policy {verified.get('status')}, eligibility {verified.get('eligibility_status', 'checked')}"

    def insurance_claim() -> str:
        s = st["insurance"]
        claim = expect(
            s.post(
                "/insurance/claims",
                {
                    "patient_id": st["patient"]["id"],
                    "policy_id": st["policy"]["id"],
                    "visit_id": st["visit"]["id"],
                    "service_date": today.isoformat(),
                    "billed_amount": "80.00",
                    "diagnosis_code": "Z00.0",
                    "procedure_code": "CONSULT",
                    "notes": SMOKE_MARKER,
                },
            ),
            201,
            "create claim",
        )
        st["claim"] = claim
        submitted = expect(s.post(f"/insurance/claims/{claim['id']}/submit"), 200, "submit claim")
        if submitted["status"] != "submitted":
            raise SmokeFailure(f"claim status after submit is {submitted['status']}")
        approved = expect(
            s.post(
                f"/insurance/claims/{claim['id']}/status",
                {"status": "approved", "allowed_amount": "80.00", "payer_paid_amount": "64.00"},
            ),
            200,
            "approve claim",
        )
        if approved["status"] != "approved":
            raise SmokeFailure(f"claim status after approval is {approved['status']}")
        return "pending -> submitted -> approved"

    def billing_invoice() -> str:
        s = st["billing"] = r.login(BILLING_OFFICER)
        options = expect(s.get("/billing/price-options", params={"service_date": today.isoformat()}), 200, "price options")
        option_list = items(options)
        if not option_list:
            raise SmokeFailure("no billable services priced for today (empty tariff)")
        option = option_list[0]
        catalog_id = option.get("service_catalog_item_id") or option.get("catalog_item_id")
        plan_id = option.get("tariff_plan_id")
        price = expect(
            s.get(
                "/billing/resolve-price",
                params={"catalog_item_id": catalog_id, "tariff_plan_id": plan_id, "service_date": today.isoformat()},
            ),
            200,
            "resolve price",
        )
        invoice = expect(
            s.post(
                f"/billing/invoices/from-visit/{st['visit']['id']}",
                {
                    "notes": SMOKE_MARKER,
                    "line_items": [
                        {
                            "visit_id": st["visit"]["id"],
                            "service_date": today.isoformat(),
                            "service_catalog_item_id": catalog_id,
                            "tariff_plan_id": plan_id,
                            "quantity": "1",
                        }
                    ],
                },
            ),
            201,
            "invoice from visit",
        )
        st["invoice"] = invoice
        issued = expect(s.post(f"/billing/invoices/{invoice['id']}/issue"), 200, "issue invoice")
        st["invoice"] = issued
        return f"invoice {issued.get('invoice_number')} {issued['status']} total {issued['subtotal_amount']} (unit {price.get('unit_price', price.get('amount'))})"

    def billing_payment() -> str:
        s = st["billing"]
        invoice = st["invoice"]
        total = Decimal(str(invoice["balance_amount"]))
        if total <= 0:
            raise SmokeFailure(f"issued invoice has nothing to pay ({total})")
        part = (total / 2).quantize(Decimal("0.01"))
        expect(
            s.post(f"/billing/invoices/{invoice['id']}/payments", {"amount": str(part), "payment_method": "cash"}),
            201,
            "partial cash payment",
        )
        after = expect(s.get(f"/billing/invoices/{invoice['id']}"), 200, "read invoice after payment")
        balance = Decimal(str(after["balance_amount"]))
        if balance != total - part:
            raise SmokeFailure(f"balance {balance} != {total} - {part}")
        overpay = s.post(
            f"/billing/invoices/{invoice['id']}/payments", {"amount": str(balance + 1000), "payment_method": "card"}
        )
        expect(overpay, (400, 409, 422), "overpayment")
        expect(
            s.post(f"/billing/invoices/{invoice['id']}/payments", {"amount": str(balance), "payment_method": "card"}),
            201,
            "settle balance by card",
        )
        final = expect(s.get(f"/billing/invoices/{invoice['id']}"), 200, "read settled invoice")
        if Decimal(str(final["balance_amount"])) != 0 or final["status"] != "paid":
            raise SmokeFailure(f"invoice not settled: status={final['status']} balance={final.get('balance_due')}")
        return f"paid {part} cash + {balance} card; overpayment rejected ({overpay.status})"

    def dashboards() -> str:
        expect(st["billing"].get("/billing/dashboard"), 200, "billing dashboard")
        expect(st["insurance"].get("/insurance/dashboard"), 200, "insurance dashboard")
        found = items(
            expect(
                st["reception"].get("/reception/search", params={"patient_id": st["patient"]["id"]}),
                200,
                "reception search after billing",
            )
        )
        return f"{len(found)} reception row(s) for the smoke patient"

    def national_id_is_masked() -> str:
        s = st["reception"]
        pid = st["patient"]["id"]
        expect(s.patch(f"/patients/{pid}", {"identity_number": "AZE1234567"}), 200, "set national ID")
        shown = expect(s.get(f"/patients/{pid}"), 200, "read patient with national ID")
        if "AZE1234567" in json.dumps(shown):
            raise SmokeFailure("national ID returned unmasked on the patient record")
        # The edit form sends the masked value back; it must not overwrite the real ID.
        expect(s.patch(f"/patients/{pid}", {"identity_number": shown["identity_number"]}), 200, "echo masked ID")
        revealed = expect(s.get(f"/patients/{pid}/identifiers"), 200, "reveal national ID")
        if revealed.get("identity_number") != "AZE1234567":
            raise SmokeFailure(f"national ID changed after echoing the mask: {revealed.get('identity_number')!r}")
        return "masked on read, mask echo ignored, reveal returns original"

    def logout_ends_session() -> str:
        s = st["reception"]
        expect(s.post("/auth/logout"), 204, "logout")
        expect(s.get("/auth/me"), 401, "/auth/me after logout")
        return "401 after logout"

    steps: list[tuple[str, Callable[[], str | None], tuple[str, ...]]] = [
        ("API and database health", health, ()),
        ("Anonymous access rejected", anonymous_is_rejected, ()),
        ("Wrong password rejected", bad_password_is_rejected, ()),
        ("Receptionist signs in", reception_login, ()),
        ("Reference data present", reference_data, ("reception",)),
        ("Register patient", register_patient, ("provider",)),
        ("Edit patient (incl. clearing a field)", edit_patient, ("patient",)),
        ("Reception search finds patient", reception_search, ("patient",)),
        ("Book and confirm appointment", book_appointment, ("patient", "doctor")),
        ("Double booking rejected", double_booking_rejected, ("appointment",)),
        ("Check in (create visit)", check_in_visit, ("appointment",)),
        ("Receptionist blocked from billing", reception_cannot_bill, ("reception",)),
        ("CSRF enforced on mutations", csrf_is_enforced, ("patient",)),
        ("National ID masked on read", national_id_is_masked, ("patient",)),
        ("Insurance policy + eligibility", insurance_policy, ("patient", "provider")),
        ("Insurance claim lifecycle", insurance_claim, ("policy", "visit")),
        ("Invoice from visit + issue", billing_invoice, ("visit",)),
        ("Payments, balance, overpayment guard", billing_payment, ("invoice",)),
        ("Dashboards and search after billing", dashboards, ("billing", "insurance", "patient")),
        ("Logout ends session", logout_ends_session, ("reception",)),
    ]
    for name, fn, needs in steps:
        missing = [k for k in needs if k not in st]
        if missing:
            r.results.append((name, False, f"skipped: earlier step did not produce {', '.join(missing)}"))
            continue
        r.step(name, fn)
    return r


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="password of the seeded dev staff accounts")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="allow a non-local base URL (the run writes SMOKE_TEST records)",
    )
    args = parser.parse_args(argv)

    host = urllib.parse.urlsplit(args.base_url).hostname or ""
    if host not in LOCAL_HOSTS and not args.allow_remote:
        print(f"Refusing to write smoke records to {host}; pass --allow-remote if that is intended.", file=sys.stderr)
        return 2

    result = run(args.base_url, args.password, args.timeout)
    width = max(len(name) for name, _, _ in result.results)
    for name, ok, note in result.results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {note}")
    failed = sum(1 for _, ok, _ in result.results if not ok)
    print(f"\n{len(result.results) - failed}/{len(result.results)} steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
