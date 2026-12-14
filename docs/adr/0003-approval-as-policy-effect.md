# ADR 0003: `require_approval` is a first-class policy effect

Status: accepted · Date: 2026-12-14

Context: most real exceptions are "allowed with sign-off", not yes/no.
Decision: the policy engine returns allow, deny or require_approval. Approvals are queued with segregation of duties and matched on id, status, tool and record.
Consequences: one tool serves customers, agents and supervisors; the model cannot fabricate approvals; the review queue is a product surface.
