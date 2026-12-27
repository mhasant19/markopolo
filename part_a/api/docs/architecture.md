# Architecture

One FastAPI process, one PostgreSQL database, and calls to language models and to the payment
provider. The same process pays approved refunds in the background.

The web app is a single page that calls the same endpoints as everyone else, and decides nothing
itself. It keeps the secrets in memory only. The browser never calls the API directly: a proxy
passes `/api/...` on to it, because the API refuses admin changes that come from another website.

```mermaid
flowchart LR
    B[Browser] --> X[Proxy]
    X --> S[Web app files]
    X --> A[API]
    A --> D[(PostgreSQL)]
    A --> M[Model providers]
    A --> Y[Payment provider]
```

In production the proxy is Caddy. In development the Vite server is both the proxy and the web app.

## Modules and the path of one message

```mermaid
flowchart TD
    W[Webhook] --> C[conversations: store, lock, decide, reply]
    C --> G[agent: read the intent]
    G --> M1[Primary or fallback model]
    C --> O[orders: look up, cancel, change address]
    C --> R[refunds: request]
    O --> P[policies: check the action]
    R --> P
    P --> M2[Two judge models]
    C --> D[(Schema of the brand)]
    O --> D
    R --> D
    H[Human approver] --> R
    K[Refund worker] --> D
    K --> Y[Payment provider]
```

Every module also writes to `audit`, in the same transaction as the change it describes.
`dashboard` only reads: it asks `audit`, `conversations` and `refunds` for the figures of a brand.

## Decisions

| Decision | Why |
| --- | --- |
| The model proposes, code decides | A message can trick a model, but not the check that an order belongs to the sender |
| One database schema per brand | A query cannot reach another brand by a forgotten filter |
| Two judges on different models, which never see the message | One model's mistake is not enough to act, and a customer cannot talk to the judges |
| Orders are described by fixed sentences | A reply can only state what the database says |
| One lock per customer, held until the commit | Repeats and messages at the same moment are handled one after the other |
| A refund is unique per order, and the provider is asked before every attempt | A crash or a lost answer cannot pay twice |
| A person approves above BDT 2,000, and whenever the judges are not both sure | Money that is sent cannot be taken back |

## When something fails

| What fails | What happens |
| --- | --- |
| The primary model | The fallback model reads the message |
| Both reader models | Keyword rules answer order questions, everything else goes to a human |
| One judge | The fallback model stands in |
| Both judges | The request goes to a human |
| Anything else while a message is handled | Nothing it changed is kept, a human takes over, and the customer is told |
| The database, or anything before a message is stored | The webhook answers 503 with a reply that asks the customer to send the message again |
| The app dies | At the next start it answers the open messages and continues the open refunds |
| The payment provider | The refund is tried again with growing pauses, and after 8 attempts goes to a human |

## Known limits

- A customer stays locked while the models answer, which holds one database connection per message.
  Beyond 60 messages at once they wait for a connection. The next step is a queue with workers.
- The refund worker pays one refund after the other, so one slow payment delays the rest.
- The check on answers about the policy is a pattern. It can miss unusual wording.
