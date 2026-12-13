from __future__ import annotations

from collections import Counter
from typing import Any

_STATUS_ORDER = {"PASS": 0, "WARNING": 1, "HOLD": 2, "FAIL": 3}


def _status(value: Any) -> str:
    result = str(value or "HOLD").upper()
    return result if result in _STATUS_ORDER else "HOLD"


def _put(report: dict[str, Any], check_id: str, status: str, message: str, evidence: str) -> None:
    checks = report.setdefault("checks", [])
    item = next((row for row in checks if row.get("check_id") == check_id), None)
    if item is None:
        item = {"check_id": check_id, "domain": "Estudios técnicos", "title": check_id, "severity": "MAJOR", "scope": "RELEASE_GATE"}
        checks.append(item)
    item.update(status=_status(status), message=message, required_evidence=evidence)
    item["release_blocking"] = item["status"] in {"HOLD", "FAIL"}


def attach_engineering_study_results(
    readiness: dict[str, Any],
    study_results: dict[str, Any] | None,
    selected_components: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Attach calculated technical studies; incomplete scope and evidence remain HOLD."""
    studies = study_results or {}
    conductor = studies.get("conductor_protection") or {}
    circuits = conductor.get("circuits") or {}
    registered = len(circuits)
    declared = conductor.get("declared_total_circuits")
    scope_complete = bool(
        conductor.get("scope_complete") is True
        and isinstance(declared, int) and not isinstance(declared, bool)
        and declared > 0 and registered == declared
    )
    circuit_status = [_status(row.get("release_status")) for row in circuits.values()]
    if not scope_complete:
        conductor_status = "HOLD"
    elif "FAIL" in circuit_status:
        conductor_status = "FAIL"
    elif "HOLD" in circuit_status or _status(conductor.get("release_status")) == "HOLD":
        conductor_status = "HOLD"
    elif "WARNING" in circuit_status or _status(conductor.get("release_status")) == "WARNING":
        conductor_status = "WARNING"
    else:
        conductor_status = "PASS"
    _put(
        readiness, "CABLE-AMPACITY-DROP-FAULT", conductor_status,
        f"Memoria de circuitos: {registered}/{declared!r}. " + (
            "Scope completo: ampacidad, coordinación, caída de tensión y esfuerzo térmico evaluados para todos los circuitos declarados."
            if scope_complete else "Scope incompleto: no liberar hasta registrar todos los circuitos del unifilar DC y AC."
        ),
        "Unifilar y listado completo; material/aislamiento; método de instalación; tablas y factores de corrección; ΔU; Ik mínima/máxima; curva/tiempo de despeje; k adiabático; terminales y revisión.",
    )

    dc_rows = [row for row in circuits.values() if str(row.get("circuit_domain", "")).upper() in {"PV-DC", "BATTERY-DC", "DC"}]
    ac_rows = [row for row in circuits.values() if str(row.get("circuit_domain", "")).upper() in {"AC", "AC-LV"}]
    for check_id, rows, label in (("PROT-DC-OVERCURRENT", dc_rows, "DC"), ("PROT-AC-OVERCURRENT", ac_rows, "AC")):
        states = [_status((row.get("protection_coordination") or {}).get("release_status")) for row in rows]
        if not rows or not scope_complete:
            state = "HOLD"
        elif "FAIL" in states:
            state = "FAIL"
        elif "HOLD" in states:
            state = "HOLD"
        elif "WARNING" in states:
            state = "WARNING"
        else:
            state = "PASS"
        _put(readiness, check_id, state,
             f"{len(rows)} circuitos {label} evaluados." if rows else f"No existe un estudio de protección {label} por circuito.",
             "Ib≤In≤Iz; I2≤k2Iz cuando aplique; Icu/Icn frente a Ik; datos de dispositivo, curva, edición/cláusula y revisión OEM.")

    if any(item.get("component_type_id") == "pv_module" for item in selected_components.values()):
        gpv = studies.get("pv_string_fuse") or {}
        _put(readiness, "PROT-GPV-STRING-FUSE", _status(gpv.get("release_status")),
             "Selección gPV evaluada con Isc, Voc fría, Np, máximo fusible serie OEM, corriente inversa y capacidad de corte." if gpv else "Falta decisión documentada sobre aplicabilidad y selección del fusible gPV.",
             "Isc caliente, Voc fría, Np, MPN del fusible, categoría gPV, tensión/corriente, Icu, I²t y límite de fusible serie OEM.")

    selectivity = studies.get("protection_selectivity") or {}
    if selectivity:
        _put(readiness, "PROT-TIME-CURRENT-SELECTIVITY", _status(selectivity.get("release_status")),
             str(selectivity.get("reason") or "Curvas downstream/upstream comparadas sólo dentro del intervalo publicado, sin extrapolación."),
             "Curvas OEM con tolerancias, ajustes, Ik mínima/máxima, I²t y margen temporal entre dispositivos.")

    earth = studies.get("earth_fault_protection") or {}
    if earth:
        earth_status = _status(earth.get("release_status"))
        _put(readiness, "PROT-EARTHING", earth_status,
             str(earth.get("reason") or f"Desconexión automática evaluada para esquema {earth.get('scheme')} con valores medidos."),
             "Esquema IT/TN/TT, RA/Zs/PE, característica real del dispositivo, tiempo de desconexión, medición y cláusula local.")
        if earth.get("scheme") == "TT":
            rcd_status = "HOLD" if (
                earth_status == "PASS"
                and (
                    earth.get("measured_trip_time_s") is None
                    or earth.get("maximum_disconnection_time_s") is None
                    or not earth.get("residual_device_test_report")
                )
            ) else earth_status
            _put(readiness, "PROT-RCD", rcd_status,
                 "RA·IΔn≤UL calculado; falta referencia del ensayo de tiempo de disparo." if rcd_status == "HOLD" else "Protección TT evaluada con datos de electrodo y diferencial.",
                 "RA medido, IΔn, UL aplicable, tipo/curva RCD, tiempo de disparo y ensayo funcional.")

    spd = studies.get("spd_coordination") or {}
    if spd:
        _put(readiness, "PROT-SPD", _status(spd.get("release_status")),
             str(spd.get("reason") or "Uc/Ucpv y Up efectivo comparados con tensión continua máxima y Uw; no reemplaza evaluación de riesgo ni selección de tipo/ubicación."),
             "Sistema de tierra, Uc/Ucpv, Up, Uw, longitud/inductancia de conexión, tipo, ubicación, respaldo y riesgo de rayo.")

    if any(item.get("component_type_id") == "battery" for item in selected_components.values()):
        dispatch = studies.get("battery_dispatch") or {}
        _put(readiness, "BESS-DISPATCH-PROFILE", _status(dispatch.get("release_status")),
             str(dispatch.get("reason") or "Balance temporal PV/carga, SOC, corriente de carga/descarga y energía no servida evaluados."),
             "Perfil temporal en frontera declarada, paso temporal, eficiencias, SOC/DoD/SOH, tensiones y límites BMS por MPN/revisión.")
        pulse = studies.get("battery_pulse_2rc") or {}
        _put(readiness, "BESS-DYNAMIC-VOLTAGE-SAG", _status(pulse.get("release_status")),
             str(pulse.get("release_reason") or "Modelo 2RC exploratorio; requiere identificación y validación por SOC, temperatura y envejecimiento."),
             "OCV(SOC,T), R0/R1/C1/R2/C2 medidos, corriente(t), validación fuera de muestra y umbral BMS/inversor.")

    thermal = studies.get("thermal_derating") or {}
    critical_components = [
        row for row in selected_components.values()
        if row.get("component_type_id") in {"pv_module", "mppt_controller", "battery", "inverter", "hybrid_inverter"}
    ]
    critical_mpn = {
        str(row.get("model") or "").strip().casefold(): str(row.get("model") or "").strip()
        for row in critical_components if str(row.get("model") or "").strip()
    }
    thermal_map = thermal.get("by_mpn") or {}
    normalized_thermal = {str(key).strip().casefold(): value for key, value in thermal_map.items()}
    missing_mpn = [label for key, label in critical_mpn.items() if key not in normalized_thermal]
    selected_thermal = [normalized_thermal[key] for key in critical_mpn if key in normalized_thermal]
    identity_mismatch = []
    for key, result in zip([key for key in critical_mpn if key in normalized_thermal], selected_thermal):
        curve = result.get("curve") or {}
        evidence = curve.get("evidence") or {}
        if str(evidence.get("mpn") or "").strip().casefold() != key:
            identity_mismatch.append(critical_mpn[key])
    if critical_mpn:
        states = [_status(row.get("release_status")) for row in selected_thermal]
        if missing_mpn or identity_mismatch:
            thermal_state = "HOLD"
        elif "FAIL" in states:
            thermal_state = "FAIL"
        elif "HOLD" in states:
            thermal_state = "HOLD"
        elif "WARNING" in states:
            thermal_state = "WARNING"
        else:
            thermal_state = "PASS" if states and len(selected_thermal) == len(critical_mpn) else "HOLD"
        reasons = []
        if missing_mpn:
            reasons.append("Faltan curvas OEM para: " + ", ".join(missing_mpn))
        if identity_mismatch:
            reasons.append("MPN declarado no coincide con evidencia de curva: " + ", ".join(identity_mismatch))
        _put(
            readiness, "THERMAL-OEM-DERATING", thermal_state,
            "; ".join(reasons) if reasons else "Curvas y límites ambientales evaluados para todos los MPN críticos seleccionados.",
            "Curvas OEM por MPN/revisión exactos; T ambiente/celda; altitud; humedad; ventilación; IP y montaje.",
        )

    if any(row.get("component_type_id") in {"ac_motor", "pump"} for row in selected_components.values()):
        motor = studies.get("motor_start") or {}
        _put(readiness, "LOAD-MOTOR-START", _status(motor.get("release_status")),
             str(motor.get("reason") or "Arranque comparado con el sobre de corriente y duración OEM del inversor."),
             "Curva Iarranque(t), PF, tensión, starter/variador, ciclos/h y curva P/I(t) del inversor.")

    lifecycle = studies.get("lifecycle_economics") or {}
    if lifecycle:
        _put(readiness, "BIZ-LIFECYCLE-COST", _status(lifecycle.get("release_status")),
             str(lifecycle.get("reason") or "NPC/TCO y LCOE con flujos anuales y energía AC entregada."),
             "CAPEX/OPEX/mantenimiento; reposiciones; FX y base monetaria; frontera energética; descuento y valor residual.")

    quotes = (studies.get("commercial_bom") or {}).get("quotes") or []
    quote_mpn_counts: dict[str, int] = {}
    for quote in quotes:
        key = str(quote.get("mpn") or "").strip().casefold()
        quote_mpn_counts[key] = quote_mpn_counts.get(key, 0) + 1
    duplicate_quotes = [mpn for mpn, count in quote_mpn_counts.items() if count > 1]
    by_mpn = {str(row.get("mpn") or "").strip().casefold(): row for row in quotes}
    selected_lines = {
        str(row.get("model") or "").strip().casefold(): row
        for row in selected_components.values() if str(row.get("model") or "").strip()
    }
    required_mpn = set(selected_lines)
    missing_quotes = [selected_lines[key].get("model") for key in sorted(required_mpn - set(by_mpn))]
    wrong_destination = [
        str(by_mpn[key].get("mpn") or key)
        for key in sorted(required_mpn & set(by_mpn))
        if str(by_mpn[key].get("delivery_country") or "").strip().upper() not in {"PE", "PERU"}
    ]
    quantity_mismatch = [
        str(selected_lines[key].get("model"))
        for key in sorted(required_mpn & set(by_mpn))
        if not isinstance(by_mpn[key].get("quantity"), (int, float))
        or isinstance(by_mpn[key].get("quantity"), bool)
        or abs(float(by_mpn[key].get("quantity")) - float(selected_lines[key].get("quantity", 1))) > 1e-9
    ]
    if not selected_components or missing_quotes or duplicate_quotes or wrong_destination or quantity_mismatch:
        quote_state = "HOLD"
    else:
        states = [_status(by_mpn[key].get("status")) for key in required_mpn]
        quote_state = max(states, key=lambda value: _STATUS_ORDER[value]) if states else "HOLD"
    quote_reasons = []
    if not selected_components:
        quote_reasons.append("No hay equipos seleccionados.")
    if missing_quotes:
        quote_reasons.append("Faltan cotizaciones por MPN exacto: " + ", ".join(missing_quotes))
    if duplicate_quotes:
        quote_reasons.append("Hay varias cotizaciones por MPN; debe seleccionarse una oferta por línea BOM antes de sumar.")
    if wrong_destination:
        quote_reasons.append("La entrega declarada no es Perú para: " + ", ".join(wrong_destination))
    if quantity_mismatch:
        quote_reasons.append("La cantidad cotizada no coincide con el BOM para: " + ", ".join(quantity_mismatch))
    _put(
        readiness, "BIZ-COMMERCIAL-BOM", quote_state,
        "; ".join(quote_reasons) if quote_reasons else "Una cotización vigente y auditada por MPN y cantidad del BOM; destino Perú.",
        "Oferta por MPN/cantidad, fecha y validez, FX fechado, Incoterm y lugar, flete, tributos/importación, stock, lead time, garantía y entrega en Perú.",
    )

    compliance = studies.get("compliance_matrix") or {}
    if compliance:
        _put(readiness, "NORM-COMPLIANCE-MATRIX", _status(compliance.get("overall_status")),
             str(compliance.get("reason") or "Matriz de cumplimiento por requisito, cláusula, método y evidencia."),
             "Norma/edición/cláusula; aplicabilidad; requisito; método de verificación; cálculo/plano/ensayo; evidencia; responsable y fecha.")

    checks = readiness.get("checks") or []
    counts = Counter(_status(row.get("status")) for row in checks)
    overall = max(("PASS", "WARNING", "HOLD", "FAIL"), key=lambda name: _STATUS_ORDER[name] if counts[name] else -1) if checks else "HOLD"
    domains = []
    for domain in dict.fromkeys(row.get("domain", "Sin disciplina") for row in checks):
        rows = [row for row in checks if row.get("domain", "Sin disciplina") == domain]
        local = Counter(_status(row.get("status")) for row in rows)
        domains.append({"domain": domain, "status": max(("PASS", "WARNING", "HOLD", "FAIL"), key=lambda name: _STATUS_ORDER[name] if local[name] else -1), "pass": local["PASS"], "warning": local["WARNING"], "hold": local["HOLD"], "fail": local["FAIL"], "total": len(rows)})
    readiness["overall_status"] = overall
    readiness["counts"] = {"PASS": counts["PASS"], "WARNING": counts["WARNING"], "HOLD": counts["HOLD"], "FAIL": counts["FAIL"], "TOTAL": len(checks)}
    readiness["domain_summary"] = domains
    readiness["release_allowed"] = overall == "PASS"
    return readiness
