# 18.2.0 — case revision and run history

Additive candidate for xSyncrAI-041 over 18.1.0. Review remains required.

Explicitly upgrade the application schema to app_0029 before deploying the compatible application API/sync acceptance process. Startup never migrates. The migration adds immutable acceptance applicability observations and narrow authorized read helpers; retained historical inputs/results/receipts remain unchanged and old acceptance applicability stays unknown. Older sync processes using the existing acceptance function benefit from the transactional event trigger; producers without the canonical evaluator event do not fabricate observations.

New GET routes under the existing organization/case prefix provide revision/run discovery, run detail, frozen/effective inputs, historical checks/explanations/citations/shared participants, decision applicability and bounded exact JSON fragments. Existing current-case, correction, revision-detail, submission and decision commands retain their contracts. Worker retries remain one logical run. History metadata grants no source access, payment authority or mutation permission.

Consumers follow next_url/value_url rather than constructing cursors. Pages default to 25, maximum 100; exact JSON fragments are at most 4096 code points. Reassemble JSON fragments before parsing to preserve decimal strings and nulls. Identity/version changes return explicit conflicts; legacy unsupported/invalid/not-produced findings are labeled rather than replaced with current results. Current applicability is distinct from recorded acceptance applicability and immutable decision receipts.

Roll back exposure by disabling the new routes and deploying a compatible forward repair; retain observations and existing evidence. Populated history downgrade is refused. Empty downgrade/re-upgrade is supported only by the harness-owned disposable database. No deployment or contract review is implied by candidate publication.
