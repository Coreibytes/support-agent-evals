# ADR 0005: Append-only hash-chained audit log

Status: accepted · Date: 2026-12-14

Context: finance and compliance need to prove what the agent did and that the record was not edited.
Decision: every record includes the previous record's hash; `verify()` walks the chain; CI runs a tamper self-test.
Consequences: cheap tamper evidence now; production anchors the head hash in write-once storage without changing the format.
