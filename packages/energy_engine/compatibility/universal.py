from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Status = Literal["PASS", "FAIL", "HOLD"]


@dataclass
class RuleCheck:
    rule_id: str
    title: str
    status: Status
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class CompatibilityReport:
    status: Status
    source_component: str
    source_port: str
    target_component: str
    target_port: str
    checks: list[RuleCheck]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "source_component": self.source_component,
            "source_port": self.source_port,
            "target_component": self.target_component,
            "target_port": self.target_port,
            "checks": [asdict(item) for item in self.checks],
        }


def _normalise_medium(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    token = str(value).strip().casefold().replace("-", "_").replace(" ", "_")
    aliases = {
        "dc": "dc_power", "electrical_dc": "dc_power", "dc_electrical": "dc_power",
        "ac": "ac_power", "electrical_ac": "ac_power", "ac_electrical": "ac_power",
        "rs485": "communication", "can": "communication", "ethernet": "communication",
        "fluid": "fluid_flow", "hydraulic": "fluid_flow",
        "thermal": "thermal", "mechanical": "mechanical",
    }
    return aliases.get(token, token)


def _check(rule_id: str, title: str, status: Status, message: str,
           **evidence: Any) -> RuleCheck:
    return RuleCheck(rule_id, title, status, message, evidence)


def _range_check(
    source_min: float | None,
    source_max: float | None,
    target_min: float | None,
    target_max: float | None,
    title: str,
    unit: str,
    rule_id: str,
) -> RuleCheck:
    values = (source_min, source_max, target_min, target_max)
    evidence = {
        "source_min": source_min, "source_max": source_max,
        "target_min": target_min, "target_max": target_max, "unit": unit,
    }
    if any(value is None for value in values):
        return _check(rule_id, title, "HOLD", "Faltan límites documentados para comparar los rangos.", **evidence)
    if source_max < target_min or source_min > target_max:
        return _check(rule_id, title, "FAIL", "Los rangos operativos no tienen intersección.", **evidence)
    if source_min >= target_min and source_max <= target_max:
        return _check(rule_id, title, "PASS", "El rango de salida está contenido en el rango admitido por la entrada.", **evidence)
    return _check(rule_id, title, "HOLD", "Los rangos se solapan parcialmente; hace falta un punto de operación o una condición de diseño.", **evidence)



_VERIFIED_PORT_STATES = {"VERIFIED_FROM_SOURCE", "VERIFIED_EXPERIMENTALLY"}


def _port_evidence_verified(port: dict[str, Any]) -> bool:
    status = port.get("verification_status", "UNVERIFIED")
    source = str(port.get("source_reference") or "").strip()
    location = str(port.get("source_location") or "").strip()
    evidence = str(port.get("evidence_text") or "").strip()
    if status == "VERIFIED_FROM_SOURCE":
        return bool(source and location and evidence)
    if status == "VERIFIED_EXPERIMENTALLY":
        return bool(source and evidence)
    return False

def evaluate_connection(
    source_component: dict[str, Any],
    source_port: dict[str, Any],
    target_component: dict[str, Any],
    target_port: dict[str, Any],
    design_point: dict[str, Any] | None = None,
) -> CompatibilityReport:
    """Evaluate a directed connection without manufacturer-specific logic.

    PASS is emitted only when the implemented checks have sufficient inputs.
    Physical domains without a dedicated rule set remain HOLD rather than
    receiving a false approval.
    """
    design = design_point or {}
    checks: list[RuleCheck] = []

    source_medium = _normalise_medium(source_port.get("medium"))
    target_medium = _normalise_medium(target_port.get("medium"))
    if not source_medium or not target_medium:
        checks.append(_check("PORT-MEDIUM", "Medio físico", "HOLD",
                             "Falta el medio físico de uno o ambos puertos.",
                             source=source_port.get("medium"), target=target_port.get("medium")))
    elif source_medium != target_medium:
        checks.append(_check("PORT-MEDIUM", "Medio físico", "FAIL",
                             "Los puertos pertenecen a medios incompatibles para una conexión directa.",
                             source=source_medium, target=target_medium))
    else:
        checks.append(_check("PORT-MEDIUM", "Medio físico", "PASS",
                             "Los puertos declaran el mismo medio físico.", medium=source_medium))

    source_direction = source_port.get("direction", "unknown")
    target_direction = target_port.get("direction", "unknown")
    if source_direction == "unknown" or target_direction == "unknown":
        checks.append(_check("PORT-DIRECTION", "Direccionalidad", "HOLD",
                             "La dirección de uno o ambos puertos no está definida."))
    elif source_direction not in {"output", "bidirectional"} or target_direction not in {"input", "bidirectional"}:
        checks.append(_check("PORT-DIRECTION", "Direccionalidad", "FAIL",
                             "La conexión dirigida no es salida hacia entrada.",
                             source=source_direction, target=target_direction))
    else:
        checks.append(_check("PORT-DIRECTION", "Direccionalidad", "PASS",
                             "La dirección de los puertos permite la conexión.",
                             source=source_direction, target=target_direction))

    source_signal = source_port.get("signal_type")
    target_signal = target_port.get("signal_type")
    if source_signal and target_signal:
        if str(source_signal).strip().casefold() == str(target_signal).strip().casefold():
            checks.append(_check("PORT-SIGNAL", "Tipo de señal", "PASS",
                                 "Los tipos de señal coinciden.", signal=source_signal))
        else:
            checks.append(_check("PORT-SIGNAL", "Tipo de señal", "HOLD",
                                 "Las etiquetas de señal difieren; hace falta normalizar sus definiciones antes de declarar incompatibilidad.",
                                 source=source_signal, target=target_signal))
    else:
        checks.append(_check("PORT-SIGNAL", "Tipo de señal", "HOLD",
                             "Falta el tipo de señal en uno o ambos puertos."))

    if source_medium in {"dc_power", "ac_power"} and target_medium == source_medium:
        source_terminal = source_port.get("terminal_specification")
        target_terminal = target_port.get("terminal_specification")
        if not source_terminal or not target_terminal:
            checks.append(_check("PORT-TERMINAL", "Interfaz física de terminal", "HOLD",
                                 "Falta identificar el terminal/conector de uno o ambos puertos."))
        elif str(source_terminal).strip().casefold() == str(target_terminal).strip().casefold():
            checks.append(_check("PORT-TERMINAL", "Interfaz física de terminal", "PASS",
                                 "Los terminales declaran la misma interfaz.",
                                 terminal=source_terminal))
        else:
            checks.append(_check("PORT-TERMINAL", "Interfaz física de terminal", "HOLD",
                                 "Las interfaces de terminal difieren; debe especificarse el conductor, terminal o adaptador de transición.",
                                 source=source_terminal, target=target_terminal))

        checks.append(_range_check(
            source_port.get("voltage_min_v"), source_port.get("voltage_max_v"),
            target_port.get("voltage_min_v"), target_port.get("voltage_max_v"),
            "Rango de tensión", "V", "ELEC-VOLTAGE",
        ))

        if design.get("current_a") is not None:
            design_current = float(design["current_a"])
            limits = {
                "design_current_a": design_current,
                "source_current_max_a": source_port.get("current_max_a"),
                "target_current_max_a": target_port.get("current_max_a"),
            }
            if source_port.get("current_max_a") is None or target_port.get("current_max_a") is None:
                checks.append(_check("ELEC-CURRENT", "Corriente de diseño", "HOLD",
                                     "Falta la capacidad de corriente de uno de los puertos.", **limits))
            elif design_current < 0:
                checks.append(_check("DESIGN-CURRENT-NEGATIVE", "Corriente de diseño", "FAIL",
                                     "La corriente de diseño no puede ser negativa en este punto de conexión.", **limits))
            elif design_current <= min(float(source_port["current_max_a"]), float(target_port["current_max_a"])):
                checks.append(_check("ELEC-CURRENT", "Corriente de diseño", "PASS",
                                     "La corriente de diseño no supera los límites de ambos puertos.", **limits))
            else:
                checks.append(_check("ELEC-CURRENT", "Corriente de diseño", "FAIL",
                                     "La corriente de diseño supera la capacidad de al menos un puerto.", **limits))
        else:
            checks.append(_check("ELEC-CURRENT", "Corriente de diseño", "HOLD",
                                 "No se declaró corriente de diseño para esta conexión."))

        if design.get("power_w") is not None:
            design_power = float(design["power_w"])
            limits = {
                "design_power_w": design_power,
                "source_power_max_w": source_port.get("power_max_w"),
                "target_power_max_w": target_port.get("power_max_w"),
            }
            if source_port.get("power_max_w") is None or target_port.get("power_max_w") is None:
                checks.append(_check("ELEC-POWER", "Potencia de diseño", "HOLD",
                                     "Falta la capacidad de potencia de uno de los puertos.", **limits))
            elif design_power < 0:
                checks.append(_check("DESIGN-POWER-NEGATIVE", "Potencia de diseño", "FAIL",
                                     "La potencia de diseño no puede ser negativa.", **limits))
            elif design_power <= min(float(source_port["power_max_w"]), float(target_port["power_max_w"])):
                checks.append(_check("ELEC-POWER", "Potencia de diseño", "PASS",
                                     "La potencia de diseño no supera la capacidad declarada de ambos puertos.", **limits))
            else:
                checks.append(_check("ELEC-POWER", "Potencia de diseño", "FAIL",
                                     "La potencia de diseño supera la capacidad de al menos un puerto.", **limits))

        if design.get("voltage_v") is not None:
            voltage = float(design["voltage_v"])
            limits = {
                "design_voltage_v": voltage,
                "source_range_v": [source_port.get("voltage_min_v"), source_port.get("voltage_max_v")],
                "target_range_v": [target_port.get("voltage_min_v"), target_port.get("voltage_max_v")],
            }
            required = [
                source_port.get("voltage_min_v"), source_port.get("voltage_max_v"),
                target_port.get("voltage_min_v"), target_port.get("voltage_max_v"),
            ]
            if any(value is None for value in required):
                checks.append(_check("ELEC-OPERATING-VOLTAGE", "Tensión de diseño", "HOLD",
                                     "Faltan rangos de tensión para validar el punto de operación.", **limits))
            elif (source_port["voltage_min_v"] <= voltage <= source_port["voltage_max_v"]
                  and target_port["voltage_min_v"] <= voltage <= target_port["voltage_max_v"]):
                checks.append(_check("ELEC-OPERATING-VOLTAGE", "Tensión de diseño", "PASS",
                                     "La tensión de diseño pertenece a ambos rangos.", **limits))
            else:
                checks.append(_check("ELEC-OPERATING-VOLTAGE", "Tensión de diseño", "FAIL",
                                     "La tensión de diseño queda fuera del rango de uno de los puertos.", **limits))

        if source_medium == "dc_power":
            source_polarity = source_port.get("polarity")
            target_polarity = target_port.get("polarity")
            if source_polarity and target_polarity:
                if str(source_polarity).strip().casefold() == str(target_polarity).strip().casefold():
                    checks.append(_check("DC-POLARITY", "Polaridad", "PASS",
                                         "Las polaridades declaradas coinciden.",
                                         source=source_polarity, target=target_polarity))
                else:
                    checks.append(_check("DC-POLARITY", "Polaridad", "FAIL",
                                         "Las polaridades declaradas no coinciden.",
                                         source=source_polarity, target=target_polarity))
            else:
                checks.append(_check("DC-POLARITY", "Polaridad", "HOLD",
                                     "Falta la polaridad de uno o ambos puertos."))

        if source_medium == "ac_power":
            source_frequency = (source_port.get("frequency_min_hz"), source_port.get("frequency_max_hz"))
            target_frequency = (target_port.get("frequency_min_hz"), target_port.get("frequency_max_hz"))
            checks.append(_range_check(
                source_frequency[0], source_frequency[1],
                target_frequency[0], target_frequency[1],
                "Rango de frecuencia", "Hz", "AC-FREQUENCY",
            ))
            source_phases = source_port.get("phase_count")
            target_phases = target_port.get("phase_count")
            if source_phases is None or target_phases is None:
                checks.append(_check("AC-PHASES", "Número de fases", "HOLD",
                                     "Falta el número de fases en uno o ambos puertos."))
            elif source_phases == target_phases:
                checks.append(_check("AC-PHASES", "Número de fases", "PASS",
                                     "El número de fases coincide.", phase_count=source_phases))
            else:
                checks.append(_check("AC-PHASES", "Número de fases", "FAIL",
                                     "El número de fases no coincide.",
                                     source=source_phases, target=target_phases))

    elif source_medium == "communication" and target_medium == "communication":
        for field_name, title, rule_id in (
            ("physical_layer", "Capa física", "COM-PHYSICAL"),
            ("protocol", "Protocolo", "COM-PROTOCOL"),
        ):
            left, right = source_port.get(field_name), target_port.get(field_name)
            if not left or not right:
                checks.append(_check(rule_id, title, "HOLD", f"Falta {title.casefold()} en uno o ambos puertos."))
            elif str(left).strip().casefold() == str(right).strip().casefold():
                checks.append(_check(rule_id, title, "PASS", f"{title} compatible.", value=left))
            else:
                checks.append(_check(rule_id, title, "FAIL", f"{title} declarado no coincide.",
                                     source=left, target=right))
        left_baud, right_baud = source_port.get("baud_rate"), target_port.get("baud_rate")
        if left_baud is None or right_baud is None:
            checks.append(_check("COM-BAUD", "Velocidad de transmisión", "HOLD",
                                 "Falta la velocidad de transmisión."))
        elif left_baud == right_baud:
            checks.append(_check("COM-BAUD", "Velocidad de transmisión", "PASS",
                                 "La velocidad de transmisión coincide.", baud_rate=left_baud))
        else:
            checks.append(_check("COM-BAUD", "Velocidad de transmisión", "FAIL",
                                 "Las velocidades de transmisión son diferentes.",
                                 source=left_baud, target=right_baud))
    else:
        checks.append(_check("DOMAIN-RULESET", "Reglas del dominio", "HOLD",
                             "No existe todavía un conjunto de reglas físicas especializado para este medio. "
                             "La similitud de puertos no basta para aprobar la conexión.",
                             medium=source_medium or target_medium))

    source_evidence_verified = _port_evidence_verified(source_port)
    target_evidence_verified = _port_evidence_verified(target_port)
    if not (source_evidence_verified and target_evidence_verified):
        # Unverified declarations may reveal a possible port mismatch, but they
        # cannot establish a definitive physical FAIL. Invalid design inputs,
        # however, remain FAIL independently of port provenance.
        port_dependent_rules = {
            "PORT-MEDIUM", "PORT-DIRECTION", "PORT-SIGNAL", "PORT-TERMINAL",
            "ELEC-VOLTAGE", "ELEC-CURRENT", "ELEC-POWER", "DC-POLARITY",
            "AC-FREQUENCY", "AC-PHASES", "COM-PHYSICAL", "COM-PROTOCOL", "COM-BAUD",
        }
        for check in checks:
            if check.status == "FAIL" and check.rule_id in port_dependent_rules:
                check.status = "HOLD"
                check.message = (
                    "Posible incompatibilidad detectada, pero no puede declararse FAIL "
                    "hasta verificar las especificaciones de ambos puertos. " + check.message
                )
        checks.append(_check(
            "PORT-EVIDENCE",
            "Procedencia y verificación de puertos",
            "HOLD",
            "Ambos puertos requieren evidencia verificada: fuente, ubicación y fragmento OEM, "
            "o referencia y evidencia de ensayo.",
            source_status=source_port.get("verification_status", "UNVERIFIED"),
            target_status=target_port.get("verification_status", "UNVERIFIED"),
            source_reference=source_port.get("source_reference"),
            target_reference=target_port.get("source_reference"),
        ))

    statuses = {item.status for item in checks}
    final_status: Status = "FAIL" if "FAIL" in statuses else ("HOLD" if "HOLD" in statuses else "PASS")
    return CompatibilityReport(
        status=final_status,
        source_component=str(source_component.get("component_id", "")),
        source_port=str(source_port.get("name", source_port.get("port_id", ""))),
        target_component=str(target_component.get("component_id", "")),
        target_port=str(target_port.get("name", target_port.get("port_id", ""))),
        checks=checks,
    )
