# ESE — Execution Manifest v1

## Purpose

The execution manifest records the exact software and data context of one ESE calculation or simulation. It complements, but does not replace, the existing experiment-run and dataset-manifest contracts.

## Identity and integrity

- \`execution_fingerprint\` identifies the declared execution inputs: schema version, engine version, source revision, system/scenario IDs, model/catalog versions, parameter digest, input artifact digests and declared environment.
- The fingerprint deliberately excludes execution ID, timestamp and output artifacts. Equivalent declared inputs can therefore be compared across runs.
- \`manifest_sha256\` protects the complete manifest record except its own digest. It changes if timestamps, outputs or other recorded metadata change.
- Hashes use canonical UTF-8 JSON: sorted keys, compact separators, Unicode preserved and non-finite numbers rejected.
- Artifact hashes use SHA-256 over file bytes.

## Required caller inputs

The builder requires execution ID, engine version, source revision, system ID, scenario ID and parameters. Callers may provide model/catalog versions, environment, input/output artifacts and a UTC timestamp.

Only the digest of parameters is stored. Callers must not pass credentials, tokens or secrets in the parameter object. Artifact paths must be normalized relative POSIX paths; absolute paths and traversal are rejected.

## Interpretation limits

A valid manifest proves record integrity and identifies declared inputs. It does not prove that a calculation is physically correct, that source documents are OEM-authentic, that an output passed an engineering criterion, or that a physical experiment occurred. Those claims require separate verification evidence.

## API

Use \`build_execution_manifest(...)\` to construct a validated record, \`sha256_json(...)\` to digest JSON-compatible parameters and \`sha256_file(...)\` to hash artifact files. Re-parse serialized records with \`ExecutionManifest.model_validate(...)\` to verify both digests.
