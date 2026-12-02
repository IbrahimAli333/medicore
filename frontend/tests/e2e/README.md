Frontend browser workflow tests live here.

Use Playwright-style `*.spec.ts` files for receptionist, doctor, and other
full browser journeys that should run against the app instead of isolated
components or hooks.

Use `fixtures.ts` for deterministic users, patients, visits, and API route
mocks. That keeps browser tests stable without depending on a mutable local
database.
