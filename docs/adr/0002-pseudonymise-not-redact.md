# ADR 0002: Pseudonymise PII for the model, redact for storage

Status: accepted · Date: 2026-12-14

Context: the model needs identifiers to call tools; logs must not hold personal data.
Decision: keyed HMAC pseudonyms are substituted before the model call and reversed only in tool arguments inside the process. All sinks (audit, trace, memory) receive irreversible redactions.
Consequences: the vendor never receives raw PII; a leaked log is not a breach; the detector is a replaceable component behind `pii.detect`.
