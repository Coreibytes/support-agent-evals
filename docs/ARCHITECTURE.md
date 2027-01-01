# Northlight architecture and pilot handoff

Start with the [refund scenario](REFUND_PILOT.md), the [six tools](../support_agent/tools/support_tools.py) and the [policy settings](../config/policy.json). This is a single-tenant, synthetic example. No customer or ERP connection is present.

## 1. Where decisions happen

```mermaid
flowchart LR
  subgraph Offline["Browser · no service connection"]
    UI["Recorded branches"] --> JS["Local rule and cost exercises"]
  end
  subgraph Local["Python runtime · synthetic orders"]
    Test["Scripted provider"] --> Agent["Agent loop and budgets"]
    Agent --> Gate["Shared dispatcher"]
    MCP["MCP stdio adapter"] --> Gate
    Gate --> Policy["Role, scope and policy"]
    Policy -->|Read| Search["Order store or BM25 search"]
    Policy -->|Hold| Review["Supervisor queue"]
    Policy -->|Allow| Ledger["Test ledger"]
    Gate --> Audit["Audit events and spans"]
    Agent --> Builder["Recording scripts"]
  end
  Builder -.->|Static files only| UI
  Provider["Optional model provider"] -.-> Agent
```

The browser selects recorded Python branches and runs separate JavaScript rule, invoice and economics exercises. No model, Python process or payment API runs in the page. The local runtime calls Python tools directly. MCP clients reach the same dispatcher through the [adapter](../support_agent/mcp_server.py). There is no agent-to-agent transport. The CLI and stdio roles are trusted test inputs. Real authentication must happen upstream.

## 2. Why the first $320 request pays nothing

```mermaid
sequenceDiagram
  participant A as Agent
  participant P as Policy
  participant S as Supervisor
  participant L as Local ledger
  A->>P: Request 320 for order 1006
  P->>L: Read balance and refund history
  P-->>A: Hold and issue approval ID
  S->>P: Decide once as a separate user
  Note over P,L: A decision alone never posts money
  A->>P: Retry original request with approval ID
  P->>P: Check ownership, amount, reason, status and limits
  alt Approved and still eligible
    P->>L: Post once and consume approval
    L-->>A: Confirm simulated amount
  else Rejected, changed or repeated
    P-->>A: Refuse and explain
  end
```

**Authority boundary.** The diagram covers a customer or tier-1 request. A supervisor can initiate a direct refund within eligibility and balance limits under the current policy. A supervisor cannot approve their own queued request. Confirm whether a second approver is mandatory for all roles before any trial.

The [policy engine](../support_agent/policy.py) compares a snapshot of the requested fields and checks cumulative refunds against the threshold. The initial $200 example starts with a clean order. A second request for $120 after a posted $200 needs review. The [local journal](../support_agent/tools/store.py) uses order and cents as a conservative duplicate check. Equal legitimate installments also stop. Replace it with stable business request IDs and ledger reconciliation for an integration. Approvals remain in process memory. Posted refunds persist when export is enabled or the stdio server is used. Journal, approval and audit writes are separate operations.

## 3. Evidence and privacy

```mermaid
flowchart LR
  M["Customer text"] --> V["Mask detected identifiers"]
  V --> R["Select tier and request tools"]
  R --> Q["Retrieve policy paragraphs"]
  Q --> T["Return IDs and text"]
  T --> C{"Citations and durations supported?"}
  C -->|No| H["Fallback and human review"]
  C -->|Yes| O{"Detected PII or false payment claim?"}
  O -->|Yes| H
  O -->|No| Y["Return answer"]
  R -.-> X["Redacted traces and audit fields"]
```

Policy IDs must come from the current tool results. Duration checks compare numeric units against cited text. These checks do not prove semantic correctness, applicability or completeness. The [retrieval benchmark](../scripts/score_retrieval.py) scores 11 top results and one abstention. A live evaluation needs separate human grading, paraphrases, conflicting versions and access tests. Only scripted replies were used in the supplied recordings.

The memory lookup uses conversation and subject together. Use opaque IDs. Pattern filters have gaps, including names. The audit chain checks local consistency and cannot independently establish who authored the log or whether its end was removed.

## 4. Proposed customer trial

```mermaid
flowchart LR
  A["Discovery and baseline"] --> B["Approved historical cases"]
  B --> C["Read-only recommendations"]
  C --> D{"Safety, value and usage gates pass?"}
  D -->|No| E["Keep manual queue and investigate"]
  E --> B
  D -->|Yes| F["Sponsor authorizes limited trial"]
  F --> G["Customer and implementation partner"]
  G -.->|Exceptions to Product| A
```

| Owner | Evidence to bring | Decision |
| --- | --- | --- |
| Support lead | Prior outcomes, handling minutes, wait time, rework and disputed cases | Adjudicate differences and name the exception owner |
| Security and IT | Approved data sample, access scope, retention and system of record | Authorize a read-only trial with no payment API |
| Solution consultant | Recommended action, supporting paragraph, policy version, trace ID and reviewer | Reproduce failures and replay fixes |
| Finance and platform owner | Loaded labor rate, redeployable hours, observed usage, contract units and remaining allowance | Confirm positive value and fit within the agreed budget |
| Sponsor and implementation partner | Signed acceptance tests, ownership map, fallback procedure and escalation contact | Stop, repeat or authorize a limited next stage |

The downloadable pilot brief proposes 100 de-identified cases, including 20 held back for a blind check. Test the same mix manually and with assistance. Record all human minutes including review and corrections. Suggested gates are at least 20% less human time, at least 95% agreement, correct policy evidence and zero unauthorized actions or exposure. These are example targets. Small samples cannot establish enterprise safety. A safety failure stops the trial even if average handling time improves.

**Time and value.** The slider changes the share of ten equally weighted fictional amounts above the limit. Multiply that share by eligible assisted refund volume to estimate supervisor reviews. Subtract review hours from time saved. Credit only the reusable fraction of positive hours and charge all additional work. The example assumes one blended labor rate. Recalculate with actual review patterns and roles before a decision. These estimates are independent of the case recording.

**Usage calculation.** Monthly assisted volume equals total tickets times adoption. Each request type has an estimated mix, model calls and token counts. Multiply by sample model rates for the model-only estimate. Platform consumption needs the customer's metered event definition, units per event, existing usage and entitlement. Reconcile projected incremental units plus existing usage with that entitlement. Avoid counting costs twice.

**Finance variation.** Open Architecture and expand the supplier invoice example. It compares a mock invoice to a $10,000 purchase order. A missing receipt routes to receiving. Excess variance routes to the controller. Otherwise AP reviews. The browser example only demonstrates routing. The proposed trial would retrieve an effective policy and supply the invoice, order and receipt IDs under scoped access. Existing financial approval processes would own all posting.
