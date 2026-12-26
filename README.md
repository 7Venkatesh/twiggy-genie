# Twiggy Genie

[Open the demo](https://twiggy-genie-04uk.onrender.com/) · [API documentation](https://twiggy-genie-04uk.onrender.com/docs) · [Architecture](ARCHITECTURE.md) · [Test notes](HACKATHON_REPORT.md)

Conversational ordering for 120 restaurants and 3,000 dishes in six cities. Free-form interpretation is optional. The same typed tools serve Genie and external MCP clients. Orders, travel estimates, addresses, WhatsApp and payments are simulations. No money changes hands.

## Try it in a minute

1. Use a guest session or open Profile → Sign in or create account. Register a fictional email (e.g. your own unique demo alias at example.com) and a disposable password of 10–128 characters. Sign out and sign back in with those credentials. No shared test password. Guest carts are separate.
2. Pick Bengaluru, a nearby demo pin, and a budget of ₹500. Try “Vegetarian food without peanuts and gluten under ₹500”, then “cheapest first”, “add first”, and “make it two”. If nothing fits, choose a lower-priced option or review the limits. Catalogue labels cannot establish cross-contact safety.
3. Try “swap the first for something less spicy”. Open the tool details. Type “checkout”, inspect the actual total, and type “yes” only to place that simulated order. “No” dismisses the preview. A fresh approval is required above ₹2,000. Use “track order”, “cancel my order” or “my usual”.
4. English speech input and read-aloud are optional. Use HTTPS and allow the microphone only when desired. Wake listening can be disabled. Recording upload to Groq requires a separate Send action. Voice cannot place orders. Text also recognizes some Hinglish phrases, such as “mujhe teekha veg food 400 ke andar”.

## Run locally

Python 3.12. Run these commands from the repository root. Use 8000 for the default local origin.

```sh
python -m venv .venv
# Activate with .venv\Scripts\Activate.ps1 on Windows or source .venv/bin/activate on Linux
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open [localhost](http://127.0.0.1:8000/). The bundled organizer JSON retains the supplied IDs. No keys are needed for the baseline. The included [.env.example](.env.example) shows local model settings. Native Python reads the process environment. Docker Compose reads .env. Set APP_ORIGIN to the exact HTTPS origin or let Render supply RENDER_EXTERNAL_URL. Use one worker and set DB_PATH to writable storage. On ephemeral storage a restart can clear accounts and orders.

For optional Groq planning set LLM_PROVIDER=groq, GROQ_API_KEY as a **server secret** and LLM_MODEL to a supported JSON-capable model. The existing blueprint sets the model. For local Ollama leave the provider unset and use LLM_URL and LLM_MODEL. Set LLM_URL empty to force the offline path. Only uncertain intent interpretation needs the planner. Simple commands execute locally. Model errors fall back to rules. Hosted planning can send user text and recent turns to a provider. Use fictional data. No secret belongs in a browser, commit or screenshot.

## Evaluator and MCP client

Create a **fresh isolated user** with a JSON POST to `/api/eval/token`. The only response field is `token`. Use it as a bearer credential on the same deployment for up to 24 hours. Evaluator profiles cannot be edited. Supported diets are veg, jain, eggetarian and nonveg. The default budget is ₹500. The last diet allows any dish subject to exclusions.

```powershell
$base = 'https://twiggy-genie-04uk.onrender.com'
$body = @{city='Bengaluru'; diet='veg'; allergens=@('peanut'); budget=500} | ConvertTo-Json
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType 'application/json' -Body $body
$headers = @{Authorization="Bearer $($session.token)"; Accept='application/json, text/event-stream'}
$request = @{jsonrpc='2.0'; id=1; method='tools/list'; params=@{}} | ConvertTo-Json
(Invoke-RestMethod -Method Post -Uri "$base/mcp" -ContentType 'application/json' -Headers $headers -Body $request).result.tools.name
```

For MCP Inspector select Streamable HTTP, the URL `https://twiggy-genie-04uk.onrender.com/mcp` and the Authorization header `Bearer <token>`. Use the server-side proxy, with no browser Origin forwarded, or explicitly configure a trusted APP_ORIGIN. Initialize and list tools. Run this sequence with returned IDs.

| Tool | Arguments and outcome |
| --- | --- |
| search_restaurants | Optional city, cuisine, query, veg, min_rating, max_price, max_eta, min_spice, max_spice, exclude_allergens, quantity and sort. Returns open eligible restaurants and ranked sample bills. |
| get_menu | restaurant_id → catalogue dishes with eligible flags, labels and ETA. Check eligibility before selection. |
| add_to_cart | dish_id, quantity → validated updated bag. |
| view_cart | Empty object → items, fee, total, ETA and current constraints. |
| preview_order | Empty object → exact bill, confirmation_id and expires. Show it to the user. |
| place_order | confirmation_id only after explicit approval. If ask_again, obtain a separate yes and call again with the new ID. Returns order_id on success. |
| track_order | order_id → status and progress. |
| cancel_order | order_id → CANCELLED during the first two states. |

Additional tools cover quantity, replacement and legacy clients. Input and output JSON Schemas are discoverable. Validation failures set isError. External assistants must obtain genuine user approval. The server can verify quote state but cannot see another app’s UI.

## Tests and results

```sh
python -m unittest -q
python evaluate.py
python evaluate.py --chat
node test_genie_ui.cjs
node test_voice_wake.cjs
npm install --no-save --no-package-lock @modelcontextprotocol/sdk@1.32.3
node mcp_check.cjs
# Optional live round trip. Creates and cancels one simulated order.
node mcp_check.cjs https://twiggy-genie-04uk.onrender.com
```

Use Node 22+ for the JS checks. The no-URL client uses the official TypeScript SDK with an in-process FastAPI test adapter over pipes. A URL uses actual HTTP. The offline evaluation runs all 40 supplied intents in separate profiles, simulates a buyer choosing the first match, previews, approves and tracks when a match exists. It records JSON locally. Results are development measurements, including repeated requests. They do not measure hidden tests. Latency excludes Render and hosted inference.

| Path | Task success | Measured violation cases | Average tool calls | Mean latency | Model cost |
| --- | --- | --- | --- | --- | --- |
| ask_genie over MCP | 34/40 (85%) | 0 | 5.00 | 75.13 ms | $0 |
| Genie chat + MCP checkout | 34/40 (85%) | 0 | 5.67 | 94.37 ms | $0 |

24 scenarios reached tracking. Others include clarification, refusal and unavailable meals. Each path had three unresolved requests, two substitutions and one unmet high-value scenario. The checks cover city, availability, labels, declared diet, price arithmetic, budgets and applicable spice/time limits. A zero count covers only those checks.

## Feature status and AI usage log

- Working in local integration tests — account and profile isolation, evaluator tokens, eight required tools, chat edits, multi-allergen filtering, confirmation, cancellation, streaming events and the simulated lifecycle.
- Optional — Groq/Local Ollama planning, speech in/out, prior-order suggestion, typed Hinglish patterns, delivery map, WhatsApp simulator. Browser speech accuracy and hosted model availability depend on the environment.
- Limitations — single worker, synthetic catalogue, short-lived storage on free hosting, no verified email or password recovery, no real orders, no group links, no full multilingual voice. The recommender can ask for a rephrase or decline a swap.
- 21–26 Dec 2026 — AI assistance for the Python prototype, UI, dataset integration, service setup, voice, model planning, tests and debugging. Generated food illustrations are illustrative.
- 27 Dec 2026 — OpenAI Codex assisted with the rubric audit, evaluator and account APIs, protocol names, confirmation flow, constraint parsing, chat UX, tests and documentation. [Test notes](HACKATHON_REPORT.md) describe evidence and limitations. Review implementation and results independently before the walkthrough.
