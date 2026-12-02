# Pilot Reference Data (from the hospital)

What to collect from the hospital before the pilot and how to load it.
Load it after the admin account exists (see
[`pilot-admin-accounts.md`](pilot-admin-accounts.md)). Never load the dev or
synthetic seeds in the pilot environment.

## What to ask the hospital for

| Data | Format to ask for | Loaded through |
|---|---|---|
| Departments the pilot touches (reception, cashier, the clinics patients are booked into) | Name + short code | Admin UI → **Departments** |
| Insurers the hospital works with (e.g. Pasha Sığorta, Atəşgah) | Official name, payer/contract ID, phone, email | Admin UI → **Insurance → Providers** |
| Price list: every service the cashier bills | One row per service: code, name, category, price in AZN | `import_price_list` (below) |
| Pilot staff roster | Name, work email, role, department | Admin UI → **Staff** (see `pilot-admin-accounts.md`) |

Load in this order: departments, insurers, price list, staff. Patients are
then linked to an insurer by picking it at registration, so the insurer list
must be complete before reception starts.

## Price list import

There is no price list screen in the pilot, so prices are loaded from a CSV.
Start from [`docs/templates/price-list.csv`](../templates/price-list.csv)
(UTF-8, header row required, delete the EXAMPLE rows):

| Column | Required | Notes |
|---|---|---|
| `code` | yes | The hospital's own service code; unique; how re-imports find the service |
| `name` | yes | As it should appear on invoices (Azerbaijani) |
| `revenue_category` | yes | e.g. `consultation`, `diagnostics`, `laboratory`, `procedure` |
| `unit_price` | yes | AZN, `30.00` or `30,00` |
| `item_type` | no | `service` (default), `medication`, `supply`, `implant`, `other` |
| `description` | no | Free text |

The import is a **dry run unless `--apply` is given**: it runs every check and
prints what it would do, then rolls back. It needs an active `admin` or
`finance_staff` account; every change is audited under that person.

On the pilot machine (the CSV is piped in, nothing is copied into the container):

```bash
docker compose -f docker-compose.prod.yml exec -T api \
  python -m app.scripts.import_price_list /dev/stdin --actor-email <admin email> < price-list.csv
```

Read the summary. If it is right, run the same command with `--apply`.

Locally: `make import-price-list PRICE_LIST_CSV=price-list.csv PRICE_LIST_ACTOR=<email>`
(add `PRICE_LIST_ARGS=--apply` to commit).

Behaviour worth knowing:
- Any bad row (missing field, non-numeric or negative price, duplicate code)
  stops the whole import with line numbers; nothing is written.
- Re-running the same file changes nothing.
- A new price for an existing code becomes a new price version from
  `--effective-from` (default today). Invoices before that date keep the old
  price. Use it for price changes instead of editing anything by hand.
- An existing service keeps its name; the summary notes rows whose name differs.
- All prices go into one tariff plan (`--plan-code`, default `STANDARD`).

## Verify

1. Sign in as the billing officer → create a test invoice for a test patient:
   the service picker lists the imported services at the imported prices.
   Void the test invoice afterwards.
2. Reception → **Register patient** → Insurance step: every insurer from the
   hospital's list appears in the provider picker.
