# Universal supplier catalog search

## Purpose

The **Diseño inverso solar** page can query commercial catalogs after it derives requirements from selected components, design targets and operating scenarios. Supplier search is a sourcing step, not a technical approval step.

## Providers

### Mouser Search API v2

The adapter uses the v2 keyword endpoint or keyword-plus-manufacturer endpoint. It normalizes the manufacturer, MPN, Mouser distributor part number, description, category, datasheet URL, product URL, availability, lifecycle, lead time, MOQ, price breaks and raw product attributes.

Mouser's API documentation describes keyword and part-number searches, up to 50 results per request, and product data that includes MPN, manufacturer, availability, datasheet, lifecycle, lead time and price breaks. API key registration and usage limits are governed by Mouser.

- API documentation: https://api.mouser.com/api/docs/ui/index?urls.primaryName=api%2Fdocs%2FV2
- API access: https://www.mouser.com/en/api-search/

### Nexar / Octopart Supply API

The adapter uses OAuth 2.0 client credentials and the GraphQL `supSearch` query. It expands each part into distributor-offer rows and preserves seller, inventory level, price breaks, currency, click-through URL and factory lead time.

- API overview: https://www.altium.com/documentation/altium-developer-center/octopart/api
- Search: https://www.altium.com/documentation/altium-developer-center/octopart/api/search
- Authorization: https://www.altium.com/documentation/altium-developer-center/octopart/api/authorization
- Developer portal: https://portal.nexar.com/

Nexar/Octopart is a multi-distributor supply-chain search service for electronic components. It is not a universal catalog of photovoltaic modules, commercial MPPT controllers, inverters or residential batteries.

## Configuration

Set the credentials in process environment variables:

    MOUSER_API_KEY=
    NEXAR_CLIENT_ID=
    NEXAR_CLIENT_SECRET=

For Streamlit deployment, the same names can be supplied via the deployment's secrets manager or `.streamlit/secrets.toml`. The secrets file containing real credentials remains untracked and must never be committed.

## Search and inverse design

The page constructs a keyword query from the selected component family and only those derived variables relevant to that family. The user can add an MPN, manufacturer, or free-text qualifier. Mouser and Nexar are queried independently; failure of one provider does not suppress successful results from another.

The providers return normalized supplier candidates. Raw supplier attribute labels and values are retained. A raw attribute is mapped to a canonical engineering attribute only when its label exactly matches a catalog ID, label, explicit alias or a narrowly defined provider alias. Scalar values are converted to the canonical unit only when the provider value or attribute label supplies a parseable unit. Unknown units, duplicate aliases, ranges, tolerances and ambiguous values remain unmapped/HOLD.

Mapped provider values carry `SUPPLIER_CATALOG_CANDIDATE`, not an OEM verification state. A preliminary requirement comparison can return `CANDIDATE_PASS`, `CANDIDATE_FAIL` or `HOLD`; these results only rank or screen catalogue candidates. They never become a final engineering PASS. Until a datasheet or other approved evidence establishes the exact MPN, variant, test condition, units and source location, a candidate remains `SUPPLIER_CANDIDATE_UNVERIFIED`.

## Technical acceptance gates

1. **Discovery:** a keyword, category or MPN match has been returned by a provider.
2. **Identity:** confirm manufacturer and exact MPN / variant.
3. **Evidence:** retrieve and parse the OEM datasheet and retain revision, page/table, original value, unit and test condition.
4. **Mapping:** map source attributes into canonical engineering variables without losing original source data.
5. **Verification:** verify each critical OEM parameter and port/interface from the original evidence.
6. **Compatibility:** re-run forward and inverse equations, operating-window limits, electrical interfaces and applicable normative checks.
7. **Selection:** promote the candidate to a selected component only after the relevant engineering gates are satisfied.

Price, stock and lead-time data are volatile commercial observations. Store provider name, seller, retrieval time, currency, quantity break, URL and any regional qualification. Do not treat an API quote as a delivered price in Peru unless shipping, tax, currency conversion, and availability for the Peruvian destination are separately verified.

## Scope gap

Mouser and Nexar focus on electronic components, semiconductors, protection, interconnects and automation products. Large PV modules, commercial MPPTs, off-grid inverters and LiFePO4 batteries often require manufacturer or specialist-distributor catalogs. Those families must use separate supplier adapters or an evidence-backed manual quotation workflow. The application must never manufacture catalog matches for products that a provider did not return.


## Parametric candidate screening

The inverse-design page derives only family-relevant preliminary constraints where an implemented equation and supplied input make the required value available. Examples include cold string Voc against a controller's absolute PV voltage rating, PV array Isc against the controller's declared short-circuit input limit, hot string Vmp against the lower MPPT tracking boundary, and calculated inverter current against a busbar rating. The auxiliary DC/DC search also includes the explicit 5 V output requirement of the acquisition branch and checks the converter input range against the known nominal battery voltage.

A user can add further constraints from the universal attribute catalogue. Each filter stores a canonical attribute ID, operator, required value and unit. Candidate screening compares only mapped provider attributes with matching canonical units. Missing values, mismatched units or unmapped attributes remain HOLD. Protection-device screens are intentionally preliminary: fuse and breaker selection still require prospective fault current, cable ampacity, time-current curves, interrupting capacity and coordination. A rating comparison alone does not select a protective device.


## OEM and specialist distributor records

For PV modules, MPPT controllers, inverters, batteries and industrial products not indexed by the electronic-component aggregators, the page also provides a manual OEM/distributor record. It captures manufacturer, exact model/MPN, seller, product URL, datasheet URL, stock/availability, unit price, currency and quote reference. Each record is stamped with its UTC retrieval/entry time.

A manually registered quote is declared commercial evidence only. It does not verify the technical parameters of the model. The user must still attach/read the exact datasheet and map its parameters into the canonical attribute catalogue. Price and stock remain time-dependent observations, not fixed component ratings.


## Multiple offers and discrete system counts

Results with the same manufacturer and MPN are grouped as one component identity. Each distributor/API/manual quote remains a separate offer under that identity, including seller, distributor SKU, stock, price breaks, currency, lead time, quote reference and UTC retrieval time. This makes alternative vendors comparable without duplicating the physical component in the BOM.

Inverse calculations for series-module count, parallel-string count and battery module/string counts are treated as discrete decisions. When an algebraic inverse produces a non-integer value, the engine presents the adjacent integer candidates and does not propagate a fractional physical count. The operator must select an available integer candidate; the engine then recalculates the forward equations and records the selected count as an inferred design decision, not as an OEM specification.


## Exact manufacturer part-number lookup

The page separates an optional **exact MPN** input from free-text keyword search. When supplied, the Mouser adapter calls the part-number endpoint with exact matching and filters the response again against the requested MPN/distributor part number. Nexar uses `supSearchMpn` for a known MPN and `supSearch` for description/category/partial-number discovery. Electrical constraints are still evaluated after retrieval; an exact part-number match does not by itself establish compatibility.


## DigiKey Product Information V4

DigiKey se consulta mediante OAuth 2.0 de dos patas y Product Information V4. Configura
`DIGIKEY_CLIENT_ID` y `DIGIKEY_CLIENT_SECRET` como secretos del servidor. La búsqueda
usa el sitio regional y la moneda declarados por el usuario; no sustituye un país no
soportado por Estados Unidos ni interpreta el sitio de catálogo como confirmación de envío.
El MPN exacto se filtra por igualdad literal sobre `ManufacturerProductNumber`.
La respuesta conserva imagen, datasheet, atributos, precio por cantidad, stock, paquete,
clasificación RoHS/REACH y payload original. La API requiere una aplicación de producción
habilitada para Product Information V4; las credenciales sandbox no garantizan acceso al
catálogo de producción.


### Nexar: imagen, datasheet y especificaciones

La consulta GraphQL solicita `bestImage`, `bestDatasheet`, `specs` y datos de oferta. Estos campos pueden depender del esquema y del plan habilitado en Nexar. Si el API rechaza un campo opcional, el conector reduce la consulta en niveles y conserva la búsqueda base; no convierte una ausencia de imagen o datasheet en un dato inventado. La respuesta original se conserva para auditoría.


## Open public performance libraries (no API credentials)

The equipment cards also search the public NREL/NatLabRockies SAM CEC CSVs directly. This path is independent from Mouser/Nexar/DigiKey and does not require provider secrets.

- CEC PV modules: `deploy/libraries/CEC Modules.csv`; source URL is recorded in `data/catalogs/public_component_sources.json`. Snapshot inspected for build 2.7: version 2026.7.3, 21,677 rows, source data date 2026-06-23.
- CEC inverters: `deploy/libraries/CEC Inverters.csv`; 2,343 rows in the source snapshot inspected for build 2.7.

The files are loaded only when a user expands the public-catalog search and runs a query. Streamlit caches each downloaded DataFrame for 24 hours. Search matches manufacturer and model-name tokens, then converts the selected source row into the component schema. The raw source columns and dataset provenance are retained.

Every imported row is `PUBLIC_DATABASE_CANDIDATE`. CEC/SAM is a model-performance database, not a universally complete commercial MPN register. In particular, CEC inverters are primarily grid-connected performance records and do not establish off-grid compatibility, battery integration, surge rating, islanding or backup operation. A candidate remains unverified until the exact OEM model/variant and datasheet are checked.

For global solar-directory scale, commercial databases such as ENF advertise much larger coverage, but their downloadable Excel datasets/API are subscription products. The application must not reproduce or scrape a paywalled export. See `docs/public-component-catalogs.md` for coverage boundaries and source URLs.
