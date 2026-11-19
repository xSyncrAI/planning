# Correction contract metadata replacement

Candidate 8.0.0 replaces the unpublished-to-production 037 candidate 7.4.0. Both remain immutable for review. Relative to the previous deployed development contract 7.3.0, the correction capability is additive.

The comparator classifies newly declared required Origin/X-CSRF-Token headers and removal of unused limit/cursor query parameters on correction detail/rationale/revision-header routes as breaking relative to 7.4.0, so this replacement uses a major version. The POST already enforced owner Origin/CSRF authority when 7.4.0 was generated; this release corrects the declaration rather than weakening or introducing authentication. Clients must send the trusted Origin and current owner session proof, as documented in the correction guide. Collections retain their limit/cursor behavior; clients must omit collection query parameters on detail/rationale/header reads.

Deploy app_0013 explicitly before the new correction API and read projections. Refresh frontend/workflow consumer snapshots and generated clients together. No historical evidence, correction history, immutable analysis snapshot or previous contract release is rewritten. Initial case creation and analysis dispatch/import remain separate stories. This publication does not approve this candidate or prior inherited candidates.
