# How a Twiggy order works

```mermaid
flowchart TD
    A[Browser or English voice] --> B[Genie chat]
    B --> C[Intent parser]
    C --> D[Optional read-only LLM]
    D --> C
    C --> E[Typed tool dispatcher]
    F[External MCP client] --> G[Streamable HTTP /mcp]
    G --> E
    H[Commerce API] --> E
    E --> I[Profile and cart checks]
    I --> J[Catalogue]
    I --> K[SQLite]
    E --> L[Tool and reply events]
    L --> A
```

## Boundaries

- **accounts.py** issues bearer credentials and validates an opaque session against an owner. A user can sign in on a second device without transferring the first device's token. Evaluation tokens create independent fixed profiles. Account and guest profile updates clear stale chat and quote state.
- **main.py** owns FastAPI routing and the transaction boundary. MCP uses stateless Streamable HTTP with JSON responses, notification acknowledgement and HTTP 405 for an unsupported standalone GET. It shares the typed executor with REST and the in-process agent. No self-HTTP hop is required. **contract.py** defines inputs and validated structured results.
- **genie.py** normalizes dietary rules and coordinated exclusions. **planner.py** combines explicit limits with an optional constrained read-only model plan. The model cannot call checkout, issue approval IDs or determine prices. Restaurant descriptions are omitted from public tools and model context. **agent.py** dispatches the same validated operations, records tool timings and handles typed approval. SSE streams tool events during execution, then reply segments and final state. Order SSE reads the simulator once per second and sends changes. The browser streams via authenticated fetch.
- Restaurant ETA is the longest preparation time plus distance-based travel at 20 km/h, rounded up. Travel uses the selected pin or city centre. ₹20 delivery is charged once per bag. A restaurant must be open. One bag contains one restaurant. Exclusions are combined with the fixed profile and the stricter budget applies.

## Data model

| Store | Key | Contents |
| --- | --- | --- |
| accounts | email | Unique uid, random salt and scrypt password digest |
| sessions | token digest | uid, expiration time |
| users | token (legacy column name for internal uid) | Profile, active filters, cart, outstanding quote and last order |
| chats | owner | Latest results, transient context, 12 turns and pending approval |
| orders | id | Owner, immutable bill snapshot and creation time |
| cancellations | order_id | Timestamp, terminal cancellation |
| restaurants.json and dishes.json | original IDs | Read-only 120 stores and 3,000 menu entries |

## Approval and lifecycle

The backend stores a random confirmation ID against one user's exact bill. It expires after 120 seconds. Changing the cart, destination, profile or search invalidates the quote. Placement checks the user, ID, time, current bill and eligibility inside one SQLite write transaction. Over ₹2,000 the first approval rotates the ID and requires another approval. Successful placement consumes the quote. A different user cannot read or cancel the order.

The signed-in chat requires an immediate typed yes after a preview. A negative response dismisses it. The external MCP host must show the bill and collect user consent. Possession of a valid preview ID alone does not prove a human saw the bill.

| Elapsed seconds | State |
| --- | --- |
| 0–4 | PLACED |
| 5–9 | ACCEPTED |
| 10–19 | PREPARING |
| 20–29 | OUT_FOR_DELIVERY |
| 30+ | DELIVERED |

A user may cancel before preparation starts. CANCELLED supersedes the clock and is idempotent.

## Trade-offs

One worker and session locks simplify ordering. Indexed SQLite transactions keep the demo small. They do not provide multi-replica coordination or long-term retention on ephemeral hosting. A production deployment would use durable transactional storage, an independent identity service, shared rate limits and explicit data retention. Browser speech, map tiles and model services may contact third-party providers. Use fictional test addresses. All orders are simulated.
