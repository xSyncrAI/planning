# Citation-selection profile 13.0.0

Adds explicit matching-prompt-v2 alongside historical v1; v1 remains the default
and existing frozen envelopes/bytes are unchanged. V2 offers short case-local
citation labels with per-turn enum constraints, resolves exact immutable hashes,
and records the supported provider output, mapping and normalized output inside
bounded call audit. Compatible replay and independent application readers verify
that mapping without provider calls. Install app_0021 before selecting v2.
Expanded calls still require wf_0005/app_0020. Roll back by disabling new v2
publication, preserving existing records and compatible historical decoders.
Earlier releases remain immutable. Publication is not live acceptance evidence.
