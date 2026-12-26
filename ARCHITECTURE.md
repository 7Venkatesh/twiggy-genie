# Architecture

The browser loads / and /static from one FastAPI service. POST /session issues an anonymous bearer identity. GET /browse lists eligible dishes. POST /api/{name} and POST /mcp share typed commerce tools. See /docs for the HTTP schema. Store descriptions are excluded from search, model prompts and public menu data.

POST /chat accepts one text field. The server reads the active filters, last results and recent messages for the same identity. planner.py combines English constraints with a validated structured model plan for search, cart view, status or clarification. Search results and prices are computed from the JSON catalogue. Explicit selection commands refer only to ranked results from that session. GET /chat restores up to 12 exchanges. Preference changes invalidate chat state and preview. A striped lock serializes operations per session in one worker.

The cart is limited to one restaurant. Every change rechecks availability, diet, listed allergens, ETA and total. Preview issues a 120-second quote. An explicit client approval consumes it. Above INR 2000 a second approval requires a rotated quote. SQLite records simulated orders by owner. Tracking advances every ten seconds. Confirmation is still client-declared, not independently authenticated. Persisting multiple replicas would require shared locks, identity, durable quotas and a shared transactional database.

For a production implementation add verified identities, retention and deletion controls for stored conversations, authenticated approval, proxy-aware throttling and ingredient verification. Keep database files, environment secrets and test artifacts outside the image.
