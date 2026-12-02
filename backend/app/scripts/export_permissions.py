from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from app.models.enums import Permission, UserRole, get_role_permissions
from app.services.role_assignment import ASSIGNABLE_ROLES


HEADER = """// This file is generated from backend/app/models/enums.py and
// backend/app/services/role_assignment.py.
// Run: make permissions
// Do not edit by hand.
"""


def permission_manifest() -> dict[str, object]:
    return {
        "version": 1,
        "roles": [role.value for role in UserRole],
        "permissions": [permission.value for permission in Permission],
        "rolePermissions": {
            role.value: sorted(permission.value for permission in get_role_permissions(role))
            for role in UserRole
        },
        # Same order as ``roles`` so the UI lists them consistently.
        "assignableRoles": {
            caller.value: [role.value for role in UserRole if role in ASSIGNABLE_ROLES.get(caller, frozenset())]
            for caller in UserRole
        },
    }


def _json_literal(value: object) -> str:
    return json.dumps(value, indent=2, sort_keys=True)


def render_typescript() -> str:
    manifest = permission_manifest()
    roles = manifest["roles"]
    permissions = manifest["permissions"]
    role_permissions = manifest["rolePermissions"]
    return (
        HEADER
        + "\n"
        + f"export const BACKEND_PERMISSION_EXPORT_VERSION = {manifest['version']} as const;\n\n"
        + f"export const BACKEND_ROLES = {_json_literal(roles)} as const;\n\n"
        + "export type BackendRole = (typeof BACKEND_ROLES)[number];\n\n"
        + f"export const BACKEND_PERMISSIONS = {_json_literal(permissions)} as const;\n\n"
        + "export type BackendPermission = (typeof BACKEND_PERMISSIONS)[number];\n\n"
        + f"export const BACKEND_ROLE_PERMISSIONS = {_json_literal(role_permissions)} as const "
        + "satisfies Record<BackendRole, readonly BackendPermission[]>;\n\n"
        + "// Roles each role may assign, and whose accounts it may manage.\n"
        + f"export const BACKEND_ASSIGNABLE_ROLES = {_json_literal(manifest['assignableRoles'])} as const "
        + "satisfies Record<BackendRole, readonly BackendRole[]>;\n"
    )


def write_or_check(output: Path, *, check: bool) -> int:
    rendered = render_typescript()
    if check:
        existing = output.read_text(encoding="utf-8") if output.exists() else ""
        if existing != rendered:
            print(f"{output} is out of date. Run `make permissions`.", flush=True)
            return 1
        return 0

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export backend RBAC permissions for frontend UX gates.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("../frontend/src/lib/auth/backend-permissions.generated.ts"),
        help="Generated TypeScript output path.",
    )
    parser.add_argument("--check", action="store_true", help="Fail if the generated output is not current.")
    args = parser.parse_args(argv)
    return write_or_check(args.output, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
