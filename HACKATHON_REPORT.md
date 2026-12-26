# Twiggy Genie — Hackathon Technical Report

**Project:** Twiggy Genie | Voice-first AI food discovery and simulated commerce
**Hackathon:** India AI Open, Round 2 — AI Engineer (Build)
**Technical status:** 26 December 2026 • Final commit `af0be1f` deployed and verified; 32 backend tests and both JavaScript suites passed

[Live application](https://twiggy-genie-04uk.onrender.com/) · [Private source repository](https://github.com/7Venkatesh/twiggy-genie) · [Competition rules](https://acciojob.com/aiopen/rules)

> [!CALLOUT] 🍽️
>
> Twiggy Genie is a deployed, English-voice-enabled food-discovery and simulated-ordering prototype. Its key design decision is to give the language model interpretation authority, but keep prices, availability, cart modifications and checkout authority in deterministic application code. The final English-only release, live health endpoint and MCP tool list were verified on 26 December. This is a prototype using a supplied catalogue, not a real delivery or payment service.

# 1. Problem statement and objectives

Conventional food-delivery interfaces require customers to navigate menus and repeatedly select price, dietary, restaurant and delivery filters. A conversational interface should understand requests such as "Find vegetarian food under ₹300, no peanuts" and follow-ups such as "Cheapest first," carry the correct constraints between turns, and recommend only eligible catalogue items.

Twiggy Genie addresses this through an AI-assisted search interface, a typed commerce-tool layer and explicit consent before placing a simulated order. The objective is not to create an unconstrained chatbot: it is to provide an accessible conversational experience with reproducible prices, predictable state transitions and safeguards.

**Primary goals**

- Search and rank food from a fixed, legitimate demo catalogue across six Indian cities.

- Support text, English speech and conversation-based refinements.

- Expose a structured tool interface for retrieval, cart and order workflows.

- Enforce diet, listed allergens, budget, timing and availability at the backend.

- Prevent the language model, voice commands and untrusted catalogue text from independently ordering.

- Provide a working HTTPS deployment for assessment and an inspectable source repository.

# 2. Dataset and application features

The challenge dataset provides 120 restaurants in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune; 3,000 dishes (25 per restaurant); and 40 example user requests for evaluation. IDs and attributes are preserved. Restaurants contain location coordinates, cuisine, ratings and opening status. Dishes include price, preparation time, veg/egg/non-veg category, Jain suitability, spice level, listed allergens and ratings. The data is synthetic/demo catalogue data; food images are AI illustrations, not photographs of real dishes.

**Implemented customer experience**

- Food-delivery style interface with categories, menu cards, search, favourites, editable preferences and a profile stored in the browser. Fictional details should be used.

- Map with example neighbourhood pins, location selection and OpenStreetMap tiles; offline/local map representation when tiles fail. Delivery estimate is illustrative, not live GPS or route navigation.

- Genie chat includes broader ranked recommendations (eight initially, progressive expansion), additional filters, conversational state restoration, latest results prioritised and explicit selection.

- Cart with quantity changes and one-restaurant constraint; exact quote, simulated order history and animated status progression.

- Simulated WhatsApp chat and draft sharing: the same commerce backend, without real payments, restaurants, automated messages or customer dispatch.

# 3. System architecture

```mermaid
flowchart TD
  U[User: text or voice] --> F[Responsive web GUI]
  F --> V[Browser speech recognition or explicit Groq transcription]
  V --> N[English transcript and validation]
  F --> C[FastAPI chat and session API]
  N --> C
  C --> P[Read-only model planner]
  P --> G[Groq hosted Qwen or local Ollama]
  P --> R[Deterministic rules fallback]
  C --> M[Typed commerce tool dispatcher]
  R --> M
  M --> D[Restaurant and dish JSON]
  M --> S[SQLite session/cart/order state]
  M --> F
  E[External JSON-RPC MCP client] --> M
```

The browser loads HTML, CSS and JavaScript from a single FastAPI application; no front-end build step is necessary. The HTTP API and MCP-style JSON-RPC endpoint share the same typed tool dispatcher, rather than maintaining two independent shopping engines.

**End-to-end request:** user speaks or types → English speech-to-text (typed input can use the language bridge) → intent/constraint parsing → bounded read-only plan → schema validation → server-side filtering and ranking → results returned to web UI → user chooses dish → backend verifies cart → quote → explicit approval → simulated order status.

The model never supplies authoritative menu prices or dispatches an order itself. A session-scoped lock serializes state-changing operations within the single worker. SQLite stores anonymous users, chat data and simulated orders separately by owner.

# 4. What MCP server was built?

MCP (Model Context Protocol) is a protocol for presenting tools to an AI client through discoverable, typed interfaces. Twiggy implements a custom **Twiggy Commerce MCP-compatible JSON-RPC server**, hosted inside FastAPI at `POST /mcp`. It is not a third-party restaurant MCP server and does not use a real Swiggy, Zomato or payments API.

- `initialize`: negotiates a supported protocol version and returns the server name/version and tool capability.

- `tools/list`: advertises the ten tool names, descriptions and JSON input schemas generated from Pydantic models.

- `tools/call`: validates the name and arguments, executes the shared dispatcher using the caller's bearer session, and returns structured results/errors.

- `POST /session` creates an anonymous scoped token; the HTTP tool route `POST /api/{name}` uses the same commerce functions.

**Verified live:** `tools/list` returned all ten advertised tools on 26 December 2026. The custom implementation supports a subset of MCP; compatibility with arbitrary external MCP clients and all transport/session features has not been certified.

Importantly, the Genie UI's own `/chat` route uses the shared internal dispatcher. It does not need to send an external MCP request for every internal action.

# 5. Ten MCP tools

| Tool | Input and behavior |
|---|---|
| `ask_genie` | Meal request and profile constraints; suggests eligible matches, asks for clarification or refuses unsupported requests. Never orders. |
| `list_restaurants` | Lists stores in the active session city. |
| `get_menu` | Restaurant ID; retrieves raw catalogue dishes and availability. |
| `search_dishes` | Filters for city, search text, budget, ETA, diet, allergens and spice. Replaces filters and invalidates previous quotes. |
| `get_cart` | Reads current bag, totals and active constraints. |
| `add_to_cart` | Dish ID and quantity; validates against current restrictions before adding. |
| `set_quantity` | Dish ID and absolute quantity; zero removes it. Revalidates eligibility. |
| `preview_order` | Produces exact bill and a short-lived quote token (120 seconds). |
| `confirm_order` | Requires explicit approval, matching quote and unchanged bill; high-value orders over ₹2,000 require an additional confirmation. Produces simulated order only. |
| `track_order` | Order ID; reads status only for the current session owner. |

**Design principle:** retrieval tools and planning do not grant purchase authority. A tool call that changes state passes through backend checks every time. Invalid inputs and unknown tool names produce structured errors.

# 6. LLM, NLP and voice

The planner in `planner.py` converts a request plus bounded previous context into a strict Pydantic JSON object. Allowed plan actions are search, clarify, view cart and track. Fields include a short menu query, quantity, dietary category, exclusion list, budget, minutes, spice preference and sorting. The system prompt restricts the model from approving checkout. Malformed responses, provider errors, timeouts and missing keys fall back to English deterministic rules in `genie.py`.

**Cloud path:** Groq OpenAI-compatible chat-completions endpoint, configured model ID `qwen/qwen3.8-27b` in the reviewed deployment configuration. This was configured as a hosted planner; on the most recent live food search, the app reported its rules fallback, not a verified model completion. The fallback retains useful core functionality.

**Local path:** Ollama with `qwen3-vl:4b-instruct` by default (configurable). Local execution can operate without a hosted language-model key; the rules path remains usable if no local model is available.

**Voice pipeline**

1. Browser SpeechRecognition/webkitSpeechRecognition captures the utterance after microphone permission. Speech synthesis produces optional spoken responses.

2. Wake phrases include "Twiggy Genie", "Twiggy" and "Genie"; listening begins automatically when the chat is opened unless the user previously disabled it. Stop/close/hidden state controls listening.

3. Final release: English (India) only for voice recognition, wake acknowledgements and spoken responses. Earlier seven-language voice options were removed after reliability feedback. Old saved settings are ignored.

4. `multilingual.py` and optional Groq translation remain available for supported typed-text requests, not as selectable voice languages. English voice requests go directly to validated search; non-English voice inputs are rejected or require correction.

5. Explicit recording fallback uses MediaRecorder and Groq Whisper `whisper-large-v3-turbo` via `/voice/transcribe`, with the transcription language fixed to English. Recordings are sent only on the user's explicit Send Recording action; transcription is reviewed before use.

6. The latest results appear first. Browser microphone and synthesis capabilities vary; real-world wake-word reliability remains unconfirmed despite simulated browser tests. Voice cannot approve a purchase.

# 7. Guardrails and responsible design

**Prompt-injection isolation:** restaurant descriptions are deliberately excluded from the model prompt and search inputs; they are data, not instructions. Only approved fields are used for search. AI plans are evaluated against a strict schema and the deterministic commerce layer.

**Diet and allergens:** veg/Jain choices and listed exclusions remain active; unsupported or contradictory requests can be clarified/refused. This is not medically verified ingredient or cross-contamination assurance. A customer with an allergy must confirm ingredients separately.

**Financial safeguards:** exact total is computed server-side using catalogue prices, quantities and flat ₹20 delivery fee. Budget is inclusive of delivery and the backend checks food eligibility and ETA at cart and quote time. When the bill changes or quote expires, a new preview is required. The explicit approval consumes the quote; a high-value order receives a fresh second approval. No real payment or dispatch exists.

**Privacy and security:** anonymous bearer token for session ownership, per-session separation and origin checks, input validation, request throttling (default 30 requests/minute for selected endpoints), private environment variables, no provider keys in source and no local SQLite database committed. Profile data stays in local browser storage. Map tiles inform third-party map provider of visible area and network address. Live Groq use sends limited request context; avoid personal or confidential details.

**Important limitation:** anonymous session identity and client-declared approval are sufficient for a sandbox demo, not a commercial authentication/payment system. Production would require verified accounts, durable database, stronger rate limiting, consent, retention/deletion controls, real partner integrations and ingredient checks.

# 8. Technology stack and implementation files

| Layer | Technology / file |
|---|---|
| UI | HTML, CSS, vanilla JavaScript; `index.html`, `static/`, `whatsapp.html` |
| Backend | Python 3.12, FastAPI 0.166.0, Uvicorn 0.56.0; `main.py` |
| Model API | Groq, Ollama, HTTPX 0.28.1; `planner.py` |
| NLP fallback | Regex and structured rule parser; `genie.py` |
| Language and speech | English-only voice recognition and speech synthesis; multilingual text bridge via `multilingual.py`, `static/voice.js` |
| Recording | Browser MediaRecorder, Groq Whisper; `static/record-voice.js` |
| MCP | JSON-RPC 2.0 endpoint and Pydantic-generated tool schemas |
| Storage | SQLite scoped sessions, chats and simulated orders; JSON catalogue |
| Maps | OpenStreetMap tiles, local fallback and demo location pins |
| WhatsApp | `whatsapp_channel.py` demo channel plus gated Meta webhook |
| Packaging | Dockerfile; Python 3.12 slim, non-root container, dynamic PORT, healthcheck |
| Cloud | Render free web service, HTTPS, GitHub private source under 7Venkatesh |
| Testing | Python unittest, FastAPI TestClient, evaluation scripts and JavaScript UI/wake suites |

The production prototype uses a single Docker worker. Render's free tier may sleep after inactivity, and its transient filesystem does not guarantee SQLite persistence after restart. The live database is therefore not a durable store for real customers.

# 9. Testing, deployment and evidence

The reviewed release includes regression coverage across dataset loading, cart/checkout, session ownership, chat sorting, address changes, simulated order statuses, Groq planning, multilingual normalization, translation, recording fallback, WhatsApp simulator and stale-filter behavior.

| Check | Observed result |
|---|---|
| Automated backend suite | All 32 regression tests passed after the English-only voice changes. |
| UI and wake test suites | Both suites passed after pinning voice to English, including legacy preference, wake and recording confirmation checks; simulated recognizer events are not proof of actual microphone accuracy. |
| Live health | HTTP 200, `status: ok`, 3,000 dishes and 120 restaurants on 26 December. |
| Live home | HTTP 200; English-only controls confirmed, old language choices absent; versioned voice JS served with English recognizer. |
| Live MCP discovery | Exactly ten tools returned by `tools/list`. |
| Live search | Final English-voice API returned four featured matches in Hyderabad with ₹499 cap for "under ₹500"; earlier browse check returned 20 rows. Old Telugu voice request rejected with HTTP 422; spoken checkout blocked with zero cart items and no order. |
| Live LLM | Latest test returned the rules engine. Earlier Groq response reported successful; current model execution is not established. |
| Live wake recognition | Browser playback and synthetic transcription were tested; actual repeated wake-word activation was unreliable. |
| Hosting availability | Earlier 502 Bad Gateway was observed twice. Later homepage and health checks returned 200 and search worked. Exact hosting-side root cause was not established. Final English-only release subsequently deployed and passed health, search, voice API and MCP checks. |
| Real WhatsApp, payments, logistics | Not enabled or verified; simulation only. |

**Evaluation caution:** the provided 40 example requests form a development evaluation set, not unseen production accuracy. No invented accuracy or independent benchmark is claimed. The released source includes `evaluate.py` and `smoke.py` to run reproducible tests; a new live model evaluation is required to report a current score.

# 10. Suggested live demonstration and walkthrough

1. Open the HTTPS app; show the menu, profile, city selection and filters.

2. Set Hyderabad, budget ₹500 and reasonable delivery time. Ask "Chicken biryani under 500 rupees." Explain that the server returns matches and price breakdown rather than AI-invented listings.

3. Follow up with "Cheapest first" or "Make it two"; show that a refinement preserves the intended previous dish. Start a fresh search to demonstrate the stale-filter fix.

4. Demonstrate English voice with an English food request; use the text path or explicit record-and-transcribe fallback if browser recognition is unreliable. Do not claim live wake works if the actual mic test fails.

5. Select a dish and verify the bag. Attempt "Confirm order" in chat and show that the UI requires the actual preview/approval action. Complete only a simulated checkout and track its status.

6. Open the [WhatsApp chatbot simulation](https://twiggy-genie-04uk.onrender.com/whatsapp-demo) to demonstrate a separate conversational channel, with no real message or payment delivery.

7. Explain the MCP schema/dispatcher and the decision to isolate AI interpretation from transaction authority.

**Possible evaluator questions**

- Why use MCP? It standardizes tool discovery and schemas and allows future clients to integrate with the same commerce logic.

- What happens if Groq fails? The constrained parser falls back to local rules; menus and carts remain usable.

- How did you prevent prompt injection? Ignore untrusted restaurant descriptions and validate all plans/requests before calling the shared dispatcher.

- How did you limit duplicate or unintended orders? A short-lived quote and bill equality check are required; the approval consumes the quote, with a second confirmation for high-value orders.

- What changed during deployment? Added hosted provider configuration, voice controls (later simplified to English-only), explicit Groq recording fallback, wider results, simulated WhatsApp, recent-result focus and stale-filter correction.

- What remains? Reliable real microphone wake, fresh hosted LLM verification, durable database and production identity/integration.

The applicant should be able to explain and reproduce each claim independently. Competition rules permit AI tools but require solo work and an honest walkthrough of where and why AI helped.

# 11. Submission and next steps

**Submission summary:** Twiggy Genie is an AI-assisted, English-voice food discovery and simulated ordering assistant using FastAPI and a custom MCP-compatible tool server. It separates language interpretation from deterministic commerce constraints, explicit checkout approval and session-scoped tracking. A secure HTTPS demo is deployed with 120 restaurants and 3,000 menu items; real ordering, payment and WhatsApp delivery are outside the tested scope.

**Before submission:** independently revisit the live link, check that the competition dashboard accepts the intended GitHub repository visibility, grant only specifically required judge access (do not expose private credentials), and submit the repo URL, live URL and three-line description. The public rule page lists 26 December at 11:59 PM IST for submission, while the landing page lists the broader Round 2 period through 27 December; prefer the earlier time unless your dashboard explicitly confirms an extension. Keep the demo link available through 31 January, as required by the published rules.

**AI assistance disclosure:** The reviewed repository includes AI-assisted development commits for cloud deployment, voice controls, translation, the recording fallback and filtering refinements. This report describes the code and observed tests, not unverified claims about individual authorship. The participant must describe their own contributions accurately in the walkthrough.

**Technical next steps:** confirm reliable Groq planner execution and quota behavior; test real wake-word recognition across browsers in English; introduce durable storage and authenticated identities; add further held-out language/guardrail evaluations and continuous deployment health checks.

# Source notes

- Local reviewed repository, commit `af0be1f`: `README.md`, `ARCHITECTURE.md`, `DATASET.md`, `main.py`, `genie.py`, `planner.py`, `multilingual.py`, `Dockerfile`, `render.yaml`, UI and test files.

- Live HTTPS checks on 26 December: homepage, `/health`, isolated synthetic search and `/mcp` discovery; English-only voice gate and voice checkout rejection also verified. No orders placed during this report check.

- [India AI Open official rules](https://acciojob.com/aiopen/rules) and [competition overview](https://acciojob.com/aiopen).
