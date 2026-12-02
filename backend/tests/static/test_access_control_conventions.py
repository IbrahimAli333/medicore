from __future__ import annotations

import ast
from pathlib import Path


def test_access_control_uses_model_registry_for_domain_models() -> None:
    source_path = Path(__file__).resolve().parents[2] / "app/services/access_control.py"
    module = ast.parse(source_path.read_text(encoding="utf-8"))
    forbidden_prefixes = (
        "app.models.patient",
        "app.modules.appointments.models",
        "app.modules.clinical.models",
        "app.modules.emergency.models",
        "app.modules.imaging.models",
        "app.modules.inpatient.models",
        "app.modules.laboratory.models",
        "app.modules.pharmacy.models",
        "app.modules.staff.models",
        "app.modules.surgery.models",
        "app.modules.visits.models",
    )
    offenders: list[str] = []

    for node in module.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith(forbidden_prefixes):
                offenders.append(node.module)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(forbidden_prefixes):
                    offenders.append(alias.name)

    assert offenders == []
