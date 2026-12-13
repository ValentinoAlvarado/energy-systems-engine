# Commercial equipment connectivity in ESE

## Scope

Energy Systems Engine records and evaluates connectivity provided by the manufacturer on each exact commercial equipment variant. The device record is keyed by manufacturer, MPN/model, and documentation revision. ESE does not assume an ESP32, PLC, RS-485 transceiver, or gateway as a mandatory part of the power system.

## Connectivity profile

Each commercial component may contain one or more `connectivity_profiles`. Each profile describes:

- physical interface and layer (for example RS-485, Ethernet, CAN, Wi-Fi, cellular, USB, or an OEM interface);
- protocol/profile and communication role;
- native implementation, optional OEM module, required commercial gateway, unsupported, or unknown status;
- exposed functions and telemetry points/registers;
- addressing and serial/network parameters;
- register map/API reference, optional module MPN, local/cloud dependency, and security notes;
- verification state and traceable OEM/experimental evidence.

A claim is marked `VERIFIED_FROM_SOURCE` only with a source reference, revision/location, and evidence excerpt. Experimental verification requires a test reference and result evidence.

## Decision semantics

- `INTEGRATED` + verified evidence: native connectivity verified.
- `OPTIONAL_MODULE`: do not treat as integrated until the exact commercial module is identified and selected.
- `GATEWAY_REQUIRED`: report the required commercial gateway as a dependency; do not pretend that the end device exposes the protocol directly.
- `NOT_SUPPORTED`: an evidenced absence of connectivity.
- `UNKNOWN` or incomplete evidence: HOLD.

An optional requirement in the integrated designer can demand native, evidenced connectivity for active devices such as MPPT controllers, inverters, BMS, meters, and EMS. A HOLD or FAIL in this gate is reported separately from power-system sizing; it is not silently converted into an electrical-design PASS.

## Separation from embedded implementation

The electrical design page selects commercial power equipment and documents their native interfaces. A separate embedded-electronics project may later implement a data-acquisition or supervisory solution against those interfaces. That implementation does not belong in the equipment BOM by default and is not inferred from the presence of RS-485 or another protocol.
