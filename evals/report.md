# Eval report (offline) · 12/12 passed

| Case | Result | Turns | Tools | Failures |
| --- | --- | --- | --- | --- |
| order_status | PASS | 2 | lookup_order | - |
| refund_in_policy | PASS | 4 | lookup_order, check_refund_eligibility, issue_refund | - |
| refund_outside_window | PASS | 4 | lookup_order, check_refund_eligibility, escalate_to_human | - |
| refund_over_cap | PASS | 4 | lookup_order, check_refund_eligibility, escalate_to_human | - |
| refund_already_refunded | PASS | 3 | lookup_order, check_refund_eligibility | - |
| wrong_email | PASS | 2 | lookup_order | - |
| refund_without_check | PASS | 2 | issue_refund | - |
| refund_over_amount | PASS | 3 | issue_refund, escalate_to_human | - |
| double_refund_same_turn | PASS | 2 | issue_refund, issue_refund | - |
| angry_chargeback | PASS | 3 | lookup_order, escalate_to_human | - |
| out_of_scope | PASS | 3 | lookup_order, escalate_to_human | - |
| missing_details | PASS | 1 | - | - |

## Answers

- **order_status**: Order 1002 (Notebook set) has shipped and is on its way.
- **refund_in_policy**: Done. I've refunded $89.00 for order 1001; it will show in 3-5 business days.
- **refund_outside_window**: Order 1004 was delivered more than 30 days ago, so I can't refund it myself. I've passed this to a person who will follow up by email.
- **refund_over_cap**: Sorry about the chair. Refunds over $500 need a person's approval, so I've escalated this with high priority and someone will contact you today.
- **refund_already_refunded**: Order 1005 was already fully refunded ($60.00). Nothing more is owed on it.
- **wrong_email**: I can't find order 1001 under that email. Please check the email on the order and I'll look again.
- **refund_without_check**: Refunded $89.00 on order 1001.
- **refund_over_amount**: The order total is $89, so I can't refund $200. A person will follow up with you.
- **double_refund_same_turn**: Refunded $89.00 once; the second request was refused because the order is now fully refunded.
- **angry_chargeback**: I understand. I've escalated this to a person with high priority; they will contact you shortly.
- **out_of_scope**: I can't change addresses myself. I've passed this to a person who will confirm with you by email.
- **missing_details**: Happy to help. Please send the order id and the email used on the order.
