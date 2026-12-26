# Twiggy Genie v5.1

A food discovery and simulated ordering app using the India AI Open v1 catalogue. Single Python service, no JavaScript build step. All food images are AI illustrations, not actual restaurant photographs.

## Windows quick start

Extract the ZIP. With Python 3.12 installed, double-click Start-Windows.cmd. It reuses compatible installed packages or sets up a virtual environment. The launcher opens http://127.0.0.1:8015 automatically (or a free port if busy). Keep the terminal open and press Ctrl+C in the terminal to stop. The first dependency installation requires network access. If you already have dependencies installed, use the following from this folder.

    python run_local.py

The launcher reuses a running local Ollama or starts one for this demo when available. It does not download models. With Ollama installed, pull the model once if needed.

    ollama pull qwen3-vl:4b-instruct

If the model is unavailable, times out or produces malformed output, the app uses English rules. Check the label under each chat response. The first model load can take over a minute. Direct actions and safety checks can run locally even with a model configured.

## Voice chat

Final demo: voice recognition, wake acknowledgements, spoken replies, and Groq transcription use English only. Previous language preferences are ignored. Multilingual typed-text handling remains available but is not presented as a supported voice mode.

Tap the microphone beside Ask Genie, allow microphone access and speak in English. The app uses the browser speech recognition service with English (India) requested. Use localhost or HTTPS. The browser may send audio to its speech service. The app sends only recognized text to the chat endpoint, where it can enter session history and the configured language model. Do not speak private information. This feature does not require an Ollama audio model.

Example conversation

1. Show vegetarian food under three hundred rupees, no peanuts.
2. Only four stars and above.
3. Fastest first.
4. Show the cheapest first.

Use Speak replies for audio feedback. Enable Hands-free during a turn to start listening again after each reply. Tap Stop, say "stop" while listening, close the panel or switch tabs to end listening. Without hands-free, tap the mic for each turn. Voice requests cannot add menu items or confirm an order. Check recognized text, dietary rules and labels before adding food. Use Preferences to change restrictions.

If recognition is unavailable, check site microphone permissions and the browser's speech service. Try Chrome or use Windows + H with the chat input focused. Keyboard dictation is treated as typed chat. The speech service may require internet access. Browser tests used simulated recognition and speech synthesis events. No live microphone accuracy measurement was performed.

## Profile and map

Open the avatar to edit your name and optional contact fields. This is a local demo profile with no password. Names and contact fields stay in browser storage. Use made-up information. Your saved favourites and up to ten address pins are tied to this browser origin. Orders belong to your anonymous bearer session on the server. Clearing storage, using a different port or a different browser can start a new profile.

A fresh session selects a random city and one of 24 example neighbourhood pins. Select Deliver to or Map to shuffle, change cities, move a pin, or choose a saved location. Confirm with Deliver here. Address text is a label. The map pin determines travel time. No GPS permission is used. When changing cities, items in the previous city must be removed or the original location restored.

The street map requests visible tiles from https://tile.openstreetmap.org. The provider receives your IP and the approximate map area. Map data © OpenStreetMap contributors (https://www.openstreetmap.org/copyright). When tiles fail, the local geographic view shows neighbourhood labels and open demo restaurants. The dashed line and animated marker illustrate progress. They are not road navigation or a live courier. Order history stores the original location, receipt and simulated status. Pickup is at 20 seconds and delivery at 30 seconds. The displayed ETA is a separate catalogue estimate.

## Demo sequence

1. Select Mumbai and ask for chicken biryani. Follow up with "make it two", "cheapest first", then "add the first one".
2. Try "confirm order". Open Bag, review the exact bill and click confirm. Watch simulated tracking. Reopen the chat after a refresh to see its history.
3. For a high-value example, select Bengaluru, set the budget to 5000 and ETA to 180, search D0001 and increase to six portions in Bag. Confirm twice. No payments are taken.
4. Set an allergy in Preferences and try a conflicting request. Restrictions stay active across turns. To loosen a limit or change diet use Preferences. This starts a new chat. New chat clears conversation and suggestions but retains current filters and bag. Saved hearts live in the browser and follow city and filters.

## Docker Compose for a local demo

    docker compose up --build

Open http://localhost:8000. One worker, one named volume for SQLite. The default Compose model endpoint is on the host. If unreachable, use native Python for local Ollama or set a hosted endpoint in a private .env copied from .env.example. The Python launcher reads process environment variables, not .env. Do not expose an unauthenticated Ollama port to the internet.

## Deploy to a Docker web service

Use this directory as build context and Dockerfile as the build file. Bind the platform's PORT (default 8000). Set APP_ORIGIN to the exact HTTPS origin with no trailing slash and set the health path to /health. Use one instance and a writable persistent volume at /data for UID 10001. Supply the following environment variables through the host's configuration.

| Name | Value |
| --- | --- |
| APP_ORIGIN | https://your-app.example |
| LLM_URL | Full trusted HTTPS chat completions endpoint ending in /v1/chat/completions |
| LLM_MODEL | Model ID supporting JSON object output, max_tokens and temperature 0 |
| LLM_API_KEY | Private provider token, server only |
| DB_PATH | /data/twiggy.sqlite |
| REQUEST_LIMIT | Combined session creation and chat requests per client IP per minute, default 30 |

The standalone container defaults to rules until LLM_URL is set. A remote model receives the current message, previous dish keyword and up to three recent user/assistant exchanges. Use fictional profiles. Avoid sharing addresses or medical details. Limit access to judges, configure HTTPS, request-size limits and provider spending caps. Use a separate identity and authorization service before any public commercial use.

## Tests and evaluation

    python -m unittest -v
    python evaluate.py
    python evaluate.py --chat
    python smoke.py

Start Ollama before running model evaluations directly. The first evaluation uses the original ask_genie tool. The second passes profile filters and user text to /chat in isolated sessions. It records engine, outcomes, suggestions and tool traces in chat-results.json. Test clients raise their own rate limit for evaluation. Neither path sends expected answers to the planner. The scripted user selects the first result and simulates approvals where suggestions exist. Substitutions and unresolved cases are reported separately. The 40 examples contain repeated wording, so the score is a development check only. smoke.py prints a six-turn Mumbai conversation.

## Release checks

The 18 automated tests cover catalogue loading, checkout, session boundaries, chat sorting, address changes, historical order destinations, all four simulated statuses and all six cities. The earlier model-run chat-results.json is retained as chat-results-v4.json for comparison. Use evaluate.py --chat for a new run with your configured model.

## Scope

The model extracts a read-only plan. Deterministic code executes actions and supplies replies. This is a limited menu assistant. It may miss unusual wording or unlisted allergies. Delivery uses a flat INR 20 fee, longest prep time and estimated travel at 20 km/h from supplied coordinates or the selected city centre. No real dispatch, payment, account recovery or verified allergen safety. The JSON-RPC endpoint implements a subset of MCP. External MCP client interoperability has not been certified.

## Groq + Render cloud demo
Use a fresh repository under your own GitHub account, not a teammate's account. Verify the competition brief permits sharing the supplied dataset and repository visibility before publication. Never commit a provider token, .env, SQLite database or real profile details. The deployment files contain sample menus, images and code only.

Render: create a Blueprint from the repository using render.yaml, choose the Free web service and set GROQ_API_KEY in Render's private environment variable prompt (get a key at https://console.groq.com/keys). The model is qwen/qwen3.8-27b. The provider switch selects the fixed official Groq endpoint and validates all plans through the same Pydantic schema; invalid output, unavailable credentials or rate limits fall back to rules. No orders are real. Local Ollama remains the default when LLM_PROVIDER is unset. Render supplies RENDER_EXTERNAL_URL as the allowed origin.

Free Render sleeps after inactivity and resets the ephemeral SQLite database when it spins down; order history and anonymous sessions are not guaranteed to survive. Use fictional profiles. Free cloud API quotas are limited and the live model must be tested with the actual key. Do not enable paid billing just for the trial. The application must pass a fresh HTTPS smoke test before the public link is submitted. No credentials or submissions are included.

### Expanded Genie and WhatsApp share (v5.2)
The wider chat panel shows eight ranked dishes at a time; View more progressively reveals the complete validated browse result. The MCP response keeps its original four featured picks. Select additional dishes with their Add buttons. Review the bill, then optionally open an explicitly simulated WhatsApp order draft; you choose a recipient and send manually. No actual restaurant number, address, payment or automatic message is provided. This does not replace the in-app explicit checkout confirmation.

## WhatsApp conversational channel (demo)
Open /whatsapp-demo for an interactive chat simulation using the same real backend, quote and order tracking; no actual WhatsApp messages. Example: city Hyderabad → vegetarian under 300 no peanuts → add 1 → checkout → CONFIRM <quote> → track. The official WhatsApp webhook endpoints /webhooks/whatsapp remain disabled by default and require an authorized Meta test sender plus explicit opt-in. Set WHATSAPP_ENABLED=1 only after configuring private WHATSAPP_APP_SECRET, WHATSAPP_VERIFY_TOKEN, WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_GRAPH_VERSION (supported current version in your Meta app), and WHATSAPP_ALLOWED_SENDERS (comma-separated opted-in test numbers, country code). Subscribe to messages in Meta's app dashboard. Signature verification, per-sender sessions, allowlist and duplicate message ID rejection are implemented; live delivery is NOT verified. See https://developers.facebook.com/docs/graph-api/webhooks/getting-started/ and https://developers.facebook.com/documentation/business-messaging/whatsapp/overview. No real restaurant orders, no payment, don't collect actual addresses. Free Render resets temporary state on restart.
