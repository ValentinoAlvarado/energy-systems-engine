from __future__ import annotations

from collections import Counter
from typing import Any


_PRIORITY = {"PASS": 0, "WARNING": 1, "HOLD": 2, "FAIL": 3}
_ALLOWED = {"COMPLIANT", "NONCOMPLIANT", "NOT_ASSESSED", "NOT_APPLICABLE"}


class ComplianceMatrixError(ValueError):
    """Invalid requirement/applicability record in the project compliance matrix."""


def evaluate_compliance_matrix(
    *,
    rows: list[dict[str, Any]],
    jurisdiction: str,
    required_standard_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Audit a project requirement-to-evidence matrix without inventing rules.

    The engine evaluates completeness and the declared review outcome. It does
    not derive legal applicability or interpret copyrighted normative tables.
    Each requirement must be entered/reviewed by the responsible engineer.
    """
    if not str(jurisdiction or "").strip():
        raise ComplianceMatrixError("jurisdiction is required")
    if not isinstance(rows, list):
        raise ComplianceMatrixError("rows must be a list")
    required_ids = list(dict.fromkeys(str(x).strip() for x in (required_standard_ids or []) if str(x).strip()))
    checks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ComplianceMatrixError(f"rows[{index}] must be an object")
        rid = str(row.get("requirement_id") or "").strip()
        standard_id = str(row.get("standard_id") or "").strip()
        edition = str(row.get("standard_edition") or "").strip()
        clause = str(row.get("clause") or "").strip()
        requirement = str(row.get("requirement") or "").strip()
        outcome = str(row.get("outcome") or "NOT_ASSESSED").strip().upper()
        applicability = str(row.get("applicability") or "APPLICABLE").strip().upper()
        if not rid or not standard_id or not edition or not clause or not requirement:
            raise ComplianceMatrixError(
                f"rows[{index}] requires requirement_id, standard_id, standard_edition, clause and requirement"
            )
        if rid in seen:
            raise ComplianceMatrixError(f"Duplicate requirement_id: {rid}")
        seen.add(rid)
        if outcome not in _ALLOWED:
            raise ComplianceMatrixError(f"rows[{index}].outcome must be one of {sorted(_ALLOWED)}")

        evidence = str(row.get("evidence_reference") or "").strip()
        location = str(row.get("page_or_location") or "").strip()
        method = str(row.get("verification_method") or "").strip()
        reviewer = str(row.get("reviewer_id") or "").strip()
        review_date = str(row.get("review_date") or "").strip()
        reviewed = row.get("reviewed_by_engineering") is True
        na_reason = str(row.get("not_applicable_reason") or "").strip()
        missing: list[str] = []

        if applicability == "NOT_APPLICABLE":
            if not na_reason:
                missing.append("not_applicable_reason")
            if not reviewed or not reviewer or not review_date:
                missing.extend(name for name, value in (
                    ("reviewed_by_engineering", reviewed), ("reviewer_id", reviewer), ("review_date", review_date)
                ) if not value)
            status = "WARNING" if not missing else "HOLD"
            message = "No aplicable al alcance, con justificación y revisión registradas." if not missing else "La exclusión necesita justificación y revisión responsable."
        elif outcome == "NOT_ASSESSED":
            status = "HOLD"
            message = "Requisito todavía no evaluado."
        elif outcome == "COMPLIANT":
            for name, value in (
                ("evidence_reference", evidence), ("page_or_location", location),
                ("verification_method", method), ("reviewer_id", reviewer), ("review_date", review_date),
            ):
                if not value:
                    missing.append(name)
            if not reviewed:
                missing.append("reviewed_by_engineering")
            status = "PASS" if not missing else "HOLD"
            message = "Cumplimiento declarado con evidencia y revisión completas." if not missing else "La declaración de cumplimiento carece de trazabilidad/revisión suficiente."
        else:
            for name, value in (
                ("evidence_reference", evidence), ("page_or_location", location),
                ("verification_method", method), ("reviewer_id", reviewer), ("review_date", review_date),
            ):
                if not value:
                    missing.append(name)
            if not reviewed:
                missing.append("reviewed_by_engineering")
            status = "FAIL" if not missing else "HOLD"
            message = "Incumplimiento confirmado por evidencia revisada." if not missing else "Se declaró incumplimiento, pero faltan evidencias para cerrarlo."

        checks.append({
            "requirement_id": rid, "standard_id": standard_id,
            "standard_edition": edition, "clause": clause, "requirement": requirement,
            "applicability": applicability, "declared_outcome": outcome,
            "status": status, "message": message, "evidence_reference": evidence,
            "page_or_location": location, "verification_method": method,
            "reviewer_id": reviewer, "review_date": review_date, "missing": missing,
            "not_applicable_reason": na_reason,
        })

    present = {item["standard_id"] for item in checks}
    for standard_id in required_ids:
        if standard_id not in present:
            checks.append({
                "requirement_id": f"REQUIRED-STANDARD::{standard_id}",
                "standard_id": standard_id,
                "standard_edition": "REQUIRED_BY_PROJECT_SCOPE",
                "clause": "APPLICABILITY_AND_CLAUSE_MAPPING_REQUIRED",
                "requirement": "Required standard must be represented in the project matrix.",
                "applicability": "APPLICABLE",
                "declared_outcome": "NOT_ASSESSED",
                "status": "HOLD",
                "message": "No hay requisitos/cláusulas de esta referencia registrados en la matriz.",
                "evidence_reference": "", "page_or_location": "", "verification_method": "",
                "reviewer_id": "", "review_date": "", "missing": ["standard requirement rows"],
                "not_applicable_reason": "",
            })

    counts = Counter(item["status"] for item in checks)
    overall = (
        max(("PASS", "WARNING", "HOLD", "FAIL"), key=lambda x: _PRIORITY[x] if counts[x] else -1)
        if checks else "HOLD"
    )
    by_standard: list[dict[str, Any]] = []
    for standard_id in dict.fromkeys(item["standard_id"] for item in checks):
        group = [item for item in checks if item["standard_id"] == standard_id]
        statuses = Counter(item["status"] for item in group)
        standard_status = max(("PASS", "WARNING", "HOLD", "FAIL"), key=lambda x: _PRIORITY[x] if statuses[x] else -1)
        by_standard.append({"standard_id": standard_id, "status": standard_status, "requirements": len(group), **{key.lower(): statuses[key] for key in ("PASS", "WARNING", "HOLD", "FAIL")}})

    return {
        "jurisdiction": jurisdiction, "overall_status": overall, "release_status": overall,
        "counts": {key: counts[key] for key in ("PASS", "WARNING", "HOLD", "FAIL")},
        "requirements": checks, "by_standard": by_standard, "release_allowed": overall == "PASS",
        "policy": "This matrix audits the declared project decisions/evidence; it does not interpret or reproduce normative text, certify legal applicability, or replace competent engineering review.",
    }
