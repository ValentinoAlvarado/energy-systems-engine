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
            rcd_status = "HOLD" if earth_status == "PASS" and not earth.get("trip_time_test_reference") else earth_status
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
    critical_mpn = {str(row.get("model") or "").strip().casefold() for row in selected_components.values()
                    if row.get("component_type_id") in {"pv_module", "mppt_controller", "battery", "inverter", "hybrid_inverter"}}
    thermal_map = thermal.get("by_mpn") or {}
    missing_mpn = sorted(critical_mpn - {str(key).strip().casefold() for key in thermal_map})
    if critical_mpn:
        states = [_status(row.get("release_status")) for row in thermal_map.values()]
        if missing_mpn:
            thermal_state = "HOLD"
        elif "FAIL" in states:
            thermal_state = "FAIL"
        elif "HOLD" in states:
            thermal_state = "HOLD"
        elif "WARNING" in states:
            thermal_state = "WARNING"
        else:
            thermal_state = "PASS" if states else "HOLD"
        _put(readiness, "THERMAL-OEM-DERATING", thermal_state,
             "Curvas OEM aportadas para todos los MPN críticos." if not missing_mpn else "Faltan curvas OEM para: " + ", ".join(missing_mpn),
             "Curvas OEM por MPN/revisión; T ambiente/celda; altitud; humedad; ventilación; IP y montaje.")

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
    by_mpn = {str(row.get("mpn") or "").strip().casefold(): row for row in quotes}
    selected_mpn_labels = {
        str(row.get("model") or "").strip().casefold(): str(row.get("model") or "").strip()
        for row in selected_components.values() if row.get("model")
    }
    required_mpn = set(selected_mpn_labels)
    missing_quotes = [selected_mpn_labels[key] for key in sorted(required_mpn - set(by_mpn))]
    if not selected_components or missing_quotes:
        quote_state = "HOLD"
    else:
        states = [_status(by_mpn[mpn].get("status")) for mpn in required_mpn]
        quote_state = max(states, key=lambda value: _STATUS_ORDER[value]) if states else "HOLD"
    _put(readiness, "BIZ-COMMERCIAL-BOM", quote_state,
         "No hay equipos seleccionados." if not selected_components else ("Faltan cotizaciones exactas para: " + ", ".join(missing_quotes) if missing_quotes else "Cotizaciones auditadas por MPN exacto; el landed cost incluye FX, Incoterm, flete y tributos declarados."),
         "Oferta por MPN/cantidad, fecha y validez, FX fechado, Incoterm y lugar, flete, tributos/importación, stock, lead time, garantía y URL.")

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
