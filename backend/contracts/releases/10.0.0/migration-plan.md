# Contract 10.0.0 migration

071 introduces explicitly selected durable-business-v3/application-source-v3 and
business-pipeline-v2. V1/v2 bytes and decoders remain unchanged; historical and
already queued v2 requests stay deterministic. Select v3 only after both services
and the matching-capable worker/migrations are installed. Worker admission rejects
live requests without a current matching capability heartbeat. A key by itself
never enables live mode.

The application adds bounded read-only matching-assistance inspection and safe
mode/model fields on request metadata. Public Start analysis commands still reject
provider/model/credential fields. New readers preserve graph-version attribution;
old readers can continue using v2 contracts and deterministic jobs. New v3 result
readers validate advisory records separately from checks and confirmed links.

This candidate major release makes the new explicit transport boundary visible to
strict consumers. Deployment must install compatible readers before selecting v3.
Disable new live publication to roll back; preserve existing frozen jobs, records,
budget reservations and historical decoders. Do not rewrite immutable envelopes or
old releases. Matching examples are offline SDK fixtures, not real live evidence.
