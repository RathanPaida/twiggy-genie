# Twiggy Genie architecture

The web page sends chat messages to FastAPI. Genie connects back to the same service over authenticated HTTP. External assistants use that MCP address directly.

```text
Browser  → /api/chat → agent.py → /mcp ← external clients
Browser  → /api/*                 ↓
               ↘             mcp_server.py
                 commerce.py ← guards.py
                      ↓
                db.py → SQLite or Postgres
```

## Ownership and ordering

- `auth.py` hashes passwords with Argon2. Browser sign-in issues a 15-minute access JWT and a rotating refresh cookie with a seven-day session ceiling. A database session record associates the current token IDs with the account. Logout revokes the session for both REST and MCP. Evaluation accounts receive a one-day token. MCP takes the subject from the verified token. Tool arguments never specify a user. FastAPI closes the function-scoped transaction before sending its response, so the next request can immediately read a new account or cart edit.
- `seed.py` runs Alembic revisions and loads empty tables at startup. TWIGGY_CATALOG selects a JSON directory or ZIP. The organizer adapter preserves IDs and per-dish prep times. Menu IDs are strings and prices are whole rupees. Missing allergy information and an explicit empty list remain distinct. The six sample cities use fictional restaurants, fixed open flags and prices.
- `commerce.py` filters search, menu and favorites. It rechecks each cart item before preview and placement. An allergy disclosed in chat lasts through the current cart. For groups, membership points to a host cart. Each author has their own quantity and note per dish. Everyone must satisfy the combined safety rules. Only the host confirms or clears the group. A profile restriction lasts across orders.
- Each edit and placement obtains a database write lock on the cart owner. SQLite serializes writers across the database. A preview stores the user, a random identifier, the cart fingerprint, warning codes and a ten-minute deadline. Placement recomputes the fingerprint and warnings, conditionally marks the preview used, snapshots the order and clears the cart in one transaction.
- Checkout retires every other unused preview for the same account so rebuilding an identical cart requires a fresh preview.
- Orders advance every 15 seconds by default. Status derives from persisted creation time. Only PLACED and ACCEPTED can be cancelled. Chat requires a direct cancellation request and takes the order ID from the last successful placement. The live endpoint sleeps until the next stage boundary and closes database sessions between reads. A direct cancellation updates the initiating UI immediately. Other viewers can wait up to one stage interval.

- The checkout fingerprint covers per-member subtotals, notes, coupon, delivery tier, simulated GST and total. Budget warnings compare the final amount due. A combo or reorder runs in one transaction. The browser obtains a new preview before placing.
- An append-only audit table stores account ID, source, action, timestamp and a minimal outcome. Success events share their commerce transaction. Business refusals are inserted after rollback. Database triggers reject updates and deletes.

## Chat decisions

`agent.py` asks one question for an unclear request. A food clue starts a search. The optional model receives tool descriptions, recent dialogue, the profile, and frequently ordered dishes. The default offline planner uses an English, Hindi and Hinglish vocabulary and IST meal slots. The optional streaming adapter emits text deltas and buffers fragmented tool calls. It retries rate limits twice before returning a fallback. Both call the same MCP tools, for at most ten rounds per turn.

Genie stops on a successful preview. The browser displays the cart and warnings from the tool result. A later explicit yes uses the stored ID. A revision invalidates the gate. An over-budget or high-value order requires a separate second reply. No model-supplied ID or warning acknowledgment reaches placement through Genie.

The page restores up to 20 user and assistant messages through authenticated `GET /api/chat`. Preview summaries include the items and warnings. Confirmation IDs, gate state and raw tool traces stay out of the restored messages.

## Evaluation

`evals/offline.py` configures an isolated SQLite database and loopback port before loading the app. It clears the model key for the process. The pytest suite uses the same setup. `evals/run.py` creates a new account for each scenario, reads streamed tool results and checks receipts against both catalog files. No-order cases require a search and an empty final cart. The report lists individual failures and the command exits with an error if any case fails.

## Limits

- This is a simulator. It does not charge anyone, send orders to restaurants or verify ingredients. Keyword matching can miss aliases or produce false positives. Allergen metadata and text filtering alone cannot establish real-world food safety.
- MCP and REST clients can present a valid preview and warning acknowledgments without showing their conversation. Those clients must obtain consent themselves.
- With REDIS_URL set, per-account turns use renewable Redis locks and rate limits share Redis windows. Without Redis, use one worker. Configure APP_ENV=production for public environments. The evaluation endpoint is disabled in production unless explicitly enabled with a private admin key.
- Tool events stream as calls finish. Offline language support is phrase-based. Native browser speech may use an external recognition service. An optional dedicated worker runs quantized Whisper Tiny using WebAssembly. Model assets come from Hugging Face and the runtime from jsDelivr. In this mode the app decodes captured audio to 16 kHz in the browser and releases the stream before inference. The chat API receives only the reviewed message after Send. There is no server audio storage. Voice sessions cancel stale callbacks and time out.
- In the deployed rules planner, MiniLM ranks eligible menu names after search and before adding an item. The server enforces diet, prices and confirmation. An unavailable model falls back to rules. The reported model field distinguishes ranked turns from rule-only turns.
- PostgreSQL, deployed hosting, physical microphone input and live provider behavior remain unverified.

## Menu question generation

The self-hosted path runs quantized FLAN-T5 Small on CPU. The encoder reads a short request, meal slot and eligible names. The decoder selects tokens within a grammar of questions built from up to eight distinct menu items and four openings. It skips forced tokens. The resulting question cannot specify a price, claim success or call a tool. This is constrained language generation, with no fine-tuning. Model files are pinned and checked before use.

MiniLM caches only menu embeddings, excludes unavailable requested flavors and sizes, and shortlists five candidates for broader suggestion requests. When enough alternatives exist, a new request skips the last pair of dish families. The next turn may select a name or ordinal. The agent checks the stored ID against fresh search results before updating the cart. A new question clears pending order confirmation. Inference uses a single generation slot with a rules fallback.

The judge endpoint creates ordinary users with no existing orders and no refresh cookie. Render self-calls use authenticated loopback MCP. External clients continue to use the public HTTPS endpoint. See [deployment controls](DEPLOYMENT.md#4-verify-grading-and-model-access) for switches and quotas.
