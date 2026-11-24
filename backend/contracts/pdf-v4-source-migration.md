# 15.0.0 pending PDF correction sources

Deploy explicit app_0022–app_0024 migrations and the application API before the
updated correction form. Existing CSV correction sources retain their record
numbers and field/line matching rules. Existing correction commands and receipts
retain their shape and exact replay identity.

Correction-source responses now identify location_kind, page and purpose.
record_number remains an integer of at least two for CSV, and is null for PDF.
Consumers must branch on location_kind before displaying a CSV row number.
Current supported PDFs use page 1 only. A prepared_region quotes genuine prepared
text without asserting a validated extracted field value. A document_anchor
quotes a real region of that invoice when the target field has no prepared text;
it must be labeled as a document reference, never as the missing field's value.
The owner supplies the correction value and rationale under the existing
concurrency and case/line citation constraints.

Prior source IDs and correction history remain retained. Explicit upgrade adopts
source anchors for genuine earlier pending PDF cases and advances affected batch
context while preserving frozen historical requests. A subsequent owner rerun
uses that new context. Populated downgrade is refused; use forward repair.

This release does not advertise an available PDF executor, enable a model, grant
paid authorization or complete story 072. Integrated PDF starts remain gated by
server-owned extraction configuration and a compatible capability heartbeat.
Historical CSV/EML transports and current workflow routes are unchanged. Planned
PDF transport schemas remain in the independently checked pdf-v4-1 candidate.
