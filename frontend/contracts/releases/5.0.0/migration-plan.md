# Validation readiness status documentation

Candidate 5.0.0 completes the validation inspection/readiness contract introduced in candidate 4.0.0 by explicitly documenting the existing 503 readiness response with the same ValidationReadiness body as 200. This changes no runtime behavior, account API, upload admission, ordered mapping, retry equality or workflow contract. The conservative comparator classifies changes to an existing operation as breaking, so a new major and this migration note preserve its review policy. All earlier candidates remain immutable.

Consumers should handle 200 disabled/ready and 503 starting/scanner_unavailable/dependency_unavailable. Disabled native-host validation does not authorize parsing. Refresh consumer snapshots through the publication tooling and run aggregate compatibility/provenance checks. Security validation never authorizes normalization, analysis, finalization or payment. This remains a contract candidate awaiting review.
