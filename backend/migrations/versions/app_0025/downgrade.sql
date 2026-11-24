DROP FUNCTION app.sync_authorized(uuid),app.sync_sources(uuid,uuid,bigint),app.sync_freeze(uuid,uuid,bigint,jsonb),app.pdf_sync_authorized(uuid),app.pdf_sync_sources(uuid,uuid,bigint);
ALTER FUNCTION app.legacy_sync_authorized(uuid) RENAME TO sync_authorized;
ALTER FUNCTION app.legacy_sync_sources(uuid,uuid,bigint) RENAME TO sync_sources;
ALTER FUNCTION app.legacy_sync_freeze(uuid,uuid,bigint,jsonb) RENAME TO sync_freeze;
