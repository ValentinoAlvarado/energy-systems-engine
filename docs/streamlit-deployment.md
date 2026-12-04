# Streamlit Community Cloud deployment

## Canonical coordinates

- GitHub repository: \`ValentinoAlvarado/energy-systems-engine\`
- Branch: \`feat/pv-parameter-extraction-v0.1\`
- Entrypoint: \`apps/web/app.py\`
- Build marker: \`ESE-2026.12.04-EPEVER-CELL-GEOMETRY-02\`

The repository default branch is currently \`main\`. It is not the current development target for the modular ESE application. Deploy the feature branch explicitly.

## Acceptance checks after deployment

1. The left sidebar contains only the five ESE modules: Productos, Componentes externos, Atributos, Fórmulas, Comparación.
2. Streamlit's automatically discovered page list (\`app\`, \`catalogs\`, \`comparison\`, \`components\`, \`products\`) is absent.
3. The header shows build marker \`ESE-2026.12.04-EPEVER-CELL-GEOMETRY-02\`.
4. Catalog counters show 37 component types, 194 attributes and 20 formulas.
5. Selecting \`Conversión → Controlador MPPT\` preselects \`XTRA2210N-XDS2\`.
6. Uploading the EPEVER XTRA datasheet shows detected base model headers and a candidate extraction summary.
7. If the extractor returns zero candidates, expand \`Diagnóstico de extracción · tablas originales recuperadas\` and inspect the exact PDF table rows. Do not manually populate the equipment record until the model column and extracted values have been reviewed.

## Reboot and logs

Use Streamlit Community Cloud's Manage app panel to inspect Cloud logs and reboot after confirming the deployed repository coordinates. Compare the checked-out commit against the feature branch HEAD in GitHub.

A reboot does not correct an incorrectly configured repository, branch or entrypoint. If the app is attached to different GitHub coordinates, redeploy with the canonical coordinates above.
