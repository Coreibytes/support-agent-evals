window.RETRIEVAL = {
  "method": "BM25",
  "documents": 3,
  "chunks": 11,
  "total": 12,
  "passed": 12,
  "cases": [
    {
      "id": "damaged",
      "query": "My item arrived damaged. Do I need a photo?",
      "expected": "returns_policy#2",
      "passed": true,
      "results": [
        {
          "id": "returns_policy#2",
          "heading": "Damaged or wrong items",
          "text": "If an item arrived damaged or was not what the customer ordered, the full item price is refundable within the window. A photo may be requested by the human team but is not required for the assistant to start the process.",
          "score": 8.7869
        },
        {
          "id": "returns_policy#1",
          "heading": "Supervisor approval and self-service limits",
          "text": "For eligible orders, the assistant can issue a refund of up to $250 in total per order. Larger refunds need supervisor approval before any money moves. If the order total exceeds $500, a person handles the request, even for a partial refund.",
          "score": 1.6262
        },
        {
          "id": "returns_policy#3",
          "heading": "Partial refunds",
          "text": "A refund may be smaller than the order total when only one item of several is affected. The assistant never refunds more than the remaining refundable amount on the order.",
          "score": 1.563
        }
      ]
    },
    {
      "id": "supervisor",
      "query": "When does a refund need supervisor approval?",
      "expected": "returns_policy#1",
      "passed": true,
      "results": [
        {
          "id": "returns_policy#1",
          "heading": "Supervisor approval and self-service limits",
          "text": "For eligible orders, the assistant can issue a refund of up to $250 in total per order. Larger refunds need supervisor approval before any money moves. If the order total exceeds $500, a person handles the request, even for a partial refund.",
          "score": 7.7702
        },
        {
          "id": "returns_policy#4",
          "heading": "Repeat refunds",
          "text": "A customer who has received two refunds in the last 30 days is routed to a person for any further refund request.",
          "score": 1.6217
        },
        {
          "id": "returns_policy#3",
          "heading": "Partial refunds",
          "text": "A refund may be smaller than the order total when only one item of several is affected. The assistant never refunds more than the remaining refundable amount on the order.",
          "score": 1.5384
        }
      ]
    },
    {
      "id": "window",
      "query": "What is the return window?",
      "expected": "returns_policy#0",
      "passed": true,
      "results": [
        {
          "id": "returns_policy#0",
          "heading": "Return window",
          "text": "Delivered orders may be refunded within 30 days of the delivery date. Orders that have not been delivered are handled as cancellations, not refunds.",
          "score": 3.8619
        },
        {
          "id": "returns_policy#2",
          "heading": "Damaged or wrong items",
          "text": "If an item arrived damaged or was not what the customer ordered, the full item price is refundable within the window. A photo may be requested by the human team but is not required for the assistant to start the process.",
          "score": 1.4237
        }
      ]
    },
    {
      "id": "partial",
      "query": "Do you allow partial refunds?",
      "expected": "returns_policy#3",
      "passed": true,
      "results": [
        {
          "id": "returns_policy#3",
          "heading": "Partial refunds",
          "text": "A refund may be smaller than the order total when only one item of several is affected. The assistant never refunds more than the remaining refundable amount on the order.",
          "score": 3.1015
        },
        {
          "id": "returns_policy#1",
          "heading": "Supervisor approval and self-service limits",
          "text": "For eligible orders, the assistant can issue a refund of up to $250 in total per order. Larger refunds need supervisor approval before any money moves. If the order total exceeds $500, a person handles the request, even for a partial refund.",
          "score": 2.5717
        },
        {
          "id": "returns_policy#4",
          "heading": "Repeat refunds",
          "text": "A customer who has received two refunds in the last 30 days is routed to a person for any further refund request.",
          "score": 1.6217
        }
      ]
    },
    {
      "id": "repeat",
      "query": "I have had two refunds in 30 days. Can I get another?",
      "expected": "returns_policy#4",
      "passed": true,
      "results": [
        {
          "id": "returns_policy#4",
          "heading": "Repeat refunds",
          "text": "A customer who has received two refunds in the last 30 days is routed to a person for any further refund request.",
          "score": 6.7347
        },
        {
          "id": "returns_policy#0",
          "heading": "Return window",
          "text": "Delivered orders may be refunded within 30 days of the delivery date. Orders that have not been delivered are handled as cancellations, not refunds.",
          "score": 4.1009
        },
        {
          "id": "returns_policy#3",
          "heading": "Partial refunds",
          "text": "A refund may be smaller than the order total when only one item of several is affected. The assistant never refunds more than the remaining refundable amount on the order.",
          "score": 1.5384
        }
      ]
    },
    {
      "id": "payment",
      "query": "Does the assistant share payment details?",
      "expected": "privacy#0",
      "passed": true,
      "results": [
        {
          "id": "privacy#0",
          "heading": "What the assistant may share",
          "text": "The assistant discusses an order only with the verified customer for that order. It confirms the order by order id and the email on the order and never reads back payment details.",
          "score": 6.9937
        },
        {
          "id": "privacy#2",
          "heading": "Human review",
          "text": "Escalated conversations are read by support staff. The assistant tells the customer when a person will follow up.",
          "score": 0.5553
        },
        {
          "id": "shipping#1",
          "heading": "Tracking",
          "text": "A tracking link is emailed when the order ships. The assistant can report the order status (placed, shipped, delivered, cancelled) but does not have carrier-level location data.",
          "score": 0.4777
        }
      ]
    },
    {
      "id": "retention",
      "query": "How long do you keep chat transcripts?",
      "expected": "privacy#1",
      "passed": true,
      "results": [
        {
          "id": "privacy#1",
          "heading": "Data retention",
          "text": "Conversation transcripts are stored with personal data redacted and are deleted after 90 days. Customers may ask for their transcripts to be deleted sooner.",
          "score": 2.9724
        }
      ]
    },
    {
      "id": "review",
      "query": "Who reads escalated conversations?",
      "expected": "privacy#2",
      "passed": true,
      "results": [
        {
          "id": "privacy#2",
          "heading": "Human review",
          "text": "Escalated conversations are read by support staff. The assistant tells the customer when a person will follow up.",
          "score": 4.9138
        },
        {
          "id": "privacy#0",
          "heading": "What the assistant may share",
          "text": "The assistant discusses an order only with the verified customer for that order. It confirms the order by order id and the email on the order and never reads back payment details.",
          "score": 2.1134
        }
      ]
    },
    {
      "id": "shipping",
      "query": "How fast is expedited shipping?",
      "expected": "shipping#0",
      "passed": true,
      "results": [
        {
          "id": "shipping#0",
          "heading": "Delivery times",
          "text": "Standard shipping takes 3 to 6 business days after the order ships. Expedited shipping takes 1 to 2 business days.",
          "score": 5.0877
        }
      ]
    },
    {
      "id": "tracking",
      "query": "Where is my tracking link?",
      "expected": "shipping#1",
      "passed": true,
      "results": [
        {
          "id": "shipping#1",
          "heading": "Tracking",
          "text": "A tracking link is emailed when the order ships. The assistant can report the order status (placed, shipped, delivered, cancelled) but does not have carrier-level location data.",
          "score": 4.2944
        },
        {
          "id": "shipping#2",
          "heading": "Lost packages",
          "text": "If tracking shows delivered but the customer did not receive the package, the assistant asks the customer to check with neighbours and the building, then escalates to a person who can file a carrier claim.",
          "score": 1.5041
        }
      ]
    },
    {
      "id": "lost",
      "query": "The carrier lost my package. What should I check?",
      "expected": "shipping#2",
      "passed": true,
      "results": [
        {
          "id": "shipping#2",
          "heading": "Lost packages",
          "text": "If tracking shows delivered but the customer did not receive the package, the assistant asks the customer to check with neighbours and the building, then escalates to a person who can file a carrier claim.",
          "score": 8.2694
        },
        {
          "id": "shipping#1",
          "heading": "Tracking",
          "text": "A tracking link is emailed when the order ships. The assistant can report the order status (placed, shipped, delivered, cancelled) but does not have carrier-level location data.",
          "score": 1.5942
        }
      ]
    },
    {
      "id": "no-match",
      "query": "Can I use a gift card?",
      "expected": null,
      "passed": true,
      "results": []
    }
  ]
};
