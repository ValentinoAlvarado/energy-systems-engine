from __future__ import annotations

import argparse
import json
from pathlib import Path

from energy_engine.domain.models.execution_manifest import ArtifactDigest, build_execution_manifest, sha256_file
from energy_engine.domain.models.model_manifest import ModelManifest
from energy_engine.reference_cases.ng_demo_165 import run_reference_calculations

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic NG-DEMO-165 reference arithmetic.")
    parser.add_argument("--source-revision", required=True, help="Exact Git commit SHA.")
    parser.add_argument("--output-dir", default="outputs/ag12-ng165")
    args = parser.parse_args()
    fixture_path = ROOT / "data/reference_cases/ng-demo-165/ag12-rev-b.fixture.json"
    implementation_path = ROOT / "packages/energy_engine/reference_cases/ng_demo_165.py"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    result = run_reference_calculations(fixture)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = output_dir / "reference-calculations.json"
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    model_manifest = ModelManifest.build(
        model_id="ese.ng165.reference-calculations",
        model_version="1.0.0",
        implementation_module="energy_engine.reference_cases.ng_demo_165",
        implementation_sha256=sha256_file(implementation_path),
        equation_ids=["EQ-PV-MPP-001", "EQ-BAT-001", "EQ-LOAD-ENERGY-001"],
        supported_domain={"case_id": "NG-DEMO-165", "mode": "reference arithmetic"},
        limitations=result["limitations"],
    )
    model_path = output_dir / "model-manifest.json"
    model_path.write_text(json.dumps(model_manifest.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    execution_manifest = build_execution_manifest(
        execution_id="RUN-NG165-REFERENCE-001",
        engine_version="0.1.0",
        source_revision=args.source_revision,
        system_id="NG-DEMO-165",
        scenario_id="NG165-AC-LOAD-STEP-100W",
        parameters={"fixture_id": fixture["fixture_id"], "calculation_version": "1.0.0"},
        input_artifacts=[ArtifactDigest(
            artifact_id="ng165-revb-fixture",
            relative_path="data/reference_cases/ng-demo-165/ag12-rev-b.fixture.json",
            sha256=sha256_file(fixture_path),
            size_bytes=fixture_path.stat().st_size,
            media_type="application/json",
        )],
        output_artifacts=[
            ArtifactDigest(
                artifact_id="reference-calculations",
                relative_path="reference-calculations.json",
                sha256=sha256_file(result_path),
                size_bytes=result_path.stat().st_size,
                media_type="application/json",
            ),
            ArtifactDigest(
                artifact_id="model-manifest",
                relative_path="model-manifest.json",
                sha256=sha256_file(model_path),
                size_bytes=model_path.stat().st_size,
                media_type="application/json",
            ),
        ],
        model_versions={"ese.ng165.reference-calculations": "1.0.0"},
        catalog_versions={"ng-demo-165-baseline": "ESE-Rev.B"},
        environment={"python": "3.11+", "mode": "deterministic-reference"},
    )
    execution_path = output_dir / "execution-manifest.json"
    execution_path.write_text(json.dumps(execution_manifest.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "execution_fingerprint": execution_manifest.execution_fingerprint,
        "execution_manifest_sha256": execution_manifest.manifest_sha256,
        "model_manifest_sha256": model_manifest.model_manifest_sha256,
        "outputs": [str(result_path), str(model_path), str(execution_path)],
    }, indent=2))


if __name__ == "__main__":
    main()
