# Twiggy Genie · release checks

27 December 2026 · India AI Open · AI Engineer Build

The [README](README.md) lists setup, exact commands, API contract and measured evaluation results. The [architecture](ARCHITECTURE.md) explains the code and confirmation lifecycle.

## What changed after testing

| Observed failure | Change | Regression coverage |
| --- | --- | --- |
| The evaluator could not issue an identity and four expected tool names were missing | Added the profile token endpoint, canonical schemas and structured results | test_contract.py and mcp_check.cjs |
| “Without peanuts and gluten” only excluded peanut | Parse coordinated lists and combine exclusions with the stored profile on every search | test_exclusions_stream and test_profile_policy |
| A milder replacement started a fresh search | Recognize an edit, preserve portions and budget, then validate the replacement atomically | test_swap_and_yes |
| An external client needed the exact preview contract | Return confirmation_id and rotate it on high totals. Reject stale or reused IDs | test_two_approvals_and_cancel and the SDK test |

## Reproducible evidence

39 Python tests passed locally, along with both Node helper suites. A real TypeScript MCP SDK client initialized, discovered tools, searched, fetched a menu, updated a cart, previewed, placed, tracked and cancelled a simulated order via an ASGI test adapter. The test also rejected invalid and repeated IDs. This test does not measure the public network or a third-party assistant's consent UI.

Both evaluation paths passed 34 of 40 development cases. Cases 15 and 29 had no exact chicken biryani at an open store in the requested cities. Cases 20 and 34 could not match an eligible dessert. Case 6 named a restaurant absent from the supplied catalogue. Case 5 asks for ten servings under a saved ₹400 budget and expects a high-value approval. The app keeps the cap and the evaluation counts that scenario as unmet. A separate integration test checks two approvals with a feasible budget. No expectations were changed to improve the score.

## Known limits

The benchmark disables hosted inference. No live-model accuracy, microphone reliability or hidden-test score is claimed. Text offers limited phrase normalization and prior-order suggestions, and the voice mode is English only. SSE exposes tool progress and reply segments. It does not claim token-by-token model generation. Real WhatsApp delivery, restaurant dispatch and payment are outside the demo.
