# AG12 — Architecture correction 001 (implementation note)

## System boundaries
- **A / BOM-A:** NG-DEMO-165 experimental electrical plant. Its 18 existing fixture assets remain plant assets.
- **B / BOM-B:** NOMOYRA-EMBEDDED universal supervision/control platform. Hardware selection and firmware remain AG05–AG08 scope; AG12 does not select the MCU or PCB.
- **C / BOM-C:** physical inter-system accessories (cables, connectors, adapters, mounting and auxiliary power) connecting A and B. Selection remains with AG08/AG11/AG14.
- ESE remains an engineering tool; NOMOYRA GRID TWIN remains the software layer. Neither is the embedded controller.

## Integration interfaces
1. A↔B device telemetry: Modbus RTU only for OEM-verified device profiles; read-only baseline. Exact maps, pinouts, isolation and timing remain HOLD under AG08/AG05.
2. B↔Twin platform telemetry: API/MQTT transport and consumer contract remain HOLD under AG04/AG07/AG08.
3. ESE↔Twin engineering data: contract `nomoyra-twin-telemetry-envelope` v2.0.0. It requires caller-supplied `system_context` and rejects omitted/mismatched identity. It is not an actuator-control path.
4. B→A actuator control is a distinct interface, disabled/HOLD; it must never be conflated with telemetry.

## BOM separation
The AG12 fixture provides the 18 BOM-A assets. BOM-B and BOM-C are not fabricated or guessed by AG12. The ESP32 DevKit V1 30-pin vs ESP32-S3 discrepancy remains HOLD for AG00/AG05/AG06.

## Verification
The branch adds tests for missing/mismatched context and explicit plant classification. These tests supplement the existing ESE calculations and manifests; they do not prove hardware, firmware, Modbus physical, Twin endpoint, HIL, energization or regulatory compliance.
