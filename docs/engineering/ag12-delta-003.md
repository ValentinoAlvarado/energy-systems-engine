# AG12 Delta 003 — ESE Rev.0.2

## Reused
- ExecutionManifest v1 from PR #8 is reused; it is not reimplemented.
- Existing TelemetryObservation from domain/models/experiment.py is the source telemetry contract.
- Existing ESE equations are reused: pv_mpp_power in physics/pv/solar_equations.py and battery_module_nominal_energy_kwh in physics/storage/battery_equations.py.
- Fixture identity is derived from data/reference_cases/ng-demo-165/device_selection_baseline.json (Git blob SHA bb5855369c49df0a237b078971459d3f01daf702) and planned experiment experiments/ac-load-step-100w.json.

## Delta
- Added 18-asset NG-DEMO-165 ESE Rev.B fixture; BESS is Victron BAT512110740.
- Added deterministic reference arithmetic for PV tabulated MPP, battery nominal energy and planned AC load energy.
- Added versioned ESE→Twin telemetry envelope v2.0.0 with mandatory system boundary, preserving IDs, UTC timestamp, quality/origin, provenance, calibration/instrument fields and lineage.
- Added ModelManifest as a separate model identity record; it is not ExecutionManifest.
- Added JSON Schemas, contract tests, runnable example and LaTeX/BibTeX contribution.

## Exact reference calculation semantics
- PV MPP = 18.95 V × 8.71 A = 165.0545 W. Source is distributor datasheet; exact OEM variant/revision and temperature coefficients remain HOLD.
- Battery nominal energy = 12.8 V × 100 Ah / 1000 = 1.28 kWh. Does not infer usable energy or autonomy.
- Planned AC load energy = 100 W × 900 s / 3600 = 25 Wh. This is schedule arithmetic, not measured energy.
- SimulationRunner remains NotImplementedError; this delta does not invoke it.

## Test evidence
Local tests in this package are recorded in logs/LOCAL_TEST_LOG.txt. They passed 8 tests using a temporary local shim for the two existing ESE equation interfaces; therefore the local calculation test is not evidence that the actual ESE package imported locally. Branch CI must execute tests against the real repository package before merge. Previous PR #8 CI evidence belongs to its earlier SHA and is not reused as evidence for this delta's final HEAD.

## Contract boundaries
AG00/AG04 must approve the proposed Twin envelope or map it to the actual Twin ingestion schema. AG07/AG08/AG09 must align field names, timestamp source, quality flags, calibration references and lineage with firmware/communications/metrology. No claim of endpoint integration, physical acquisition, calibration, SIL, HIL, or experiment execution is made.

## NotebookLM
AG12 did not repeat the master query. NotebookLM raw response and evidence register are included in AG13 source delivery (AG13_SIL_HIL_Rev1/docs/NOTEBOOKLM_RESPONSE_RAW.txt, NOTEBOOKLM_EVIDENCE_REGISTER.md). No AG12-specific question/answer is claimed.

## Gates and status
- G0: HOLD — AG01 applicability/protocol and AG00 interface approval pending.
- G1: HOLD — OEM, protections, as-built design and metrology closure outside AG12.
- G2: PARTIAL PASS — fixture, deterministic calculations and versioned adapter implemented; endpoint, firmware, real raw data and full run manifest remain HOLD.
- G3: HOLD — no general SimulationRunner or solver-backed SIL.
- G4: HOLD — no authorized/executed physical experiment or raw dataset.
- G5: PARTIAL — standalone .tex and .bib delivered; Overleaf Rev.08 integration/compilation not audited.


## AG00_ARCHITECTURE_CORRECTION_001 — AG12 application (Rev.0.3)
- NG-DEMO-165 is the experimental plant and BOM-A. Its existing 18 selected assets remain plant assets; the fixture schema is now 1.1.0 with explicit system boundary metadata.
- NOMOYRA-EMBEDDED is the separate universal embedded platform and BOM-B. AG12 does not select its MCU, PCB, power supply, transceivers, isolation or enclosure. The ESP32 DevKit V1 vs ESP32-S3 discrepancy remains HOLD for AG00/AG05/AG06.
- BOM-C contains only inter-system physical accessories. AG12 defines the boundary but does not invent cable/connector/adaptor MPNs.
- ESE remains the engineering tool, not the embedded firmware/controller. The ESE→Twin envelope is v2.0.0 and requires caller-supplied `system_context`; it rejects missing or mismatched system identity. It is an engineering-data/telemetry contract, not an actuator-control channel.
- A↔B device telemetry, B↔Twin platform telemetry, ESE↔Twin engineering-data ingestion, and the separately disabled control path are distinct interfaces.
- Local contract tests and Overleaf Rev.08 compilation are recorded in the AG12 correction handoff. Endpoint acceptance, physical Modbus, target firmware, BOM-B/C final selection, HIL and energization remain HOLD.
