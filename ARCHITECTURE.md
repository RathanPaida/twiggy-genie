# Twiggy Genie architecture

[Demo and setup](README.md) · [HTTP routes and MCP tools](docs/API.md) · [Deployment controls](README.md#judge-access-settings)

A browser, an external assistant and a judge can all order from the same simulated catalog. FastAPI and MCP share the Python commerce layer. Models help interpret requests and propose dishes. The server owns identity, cart changes, prices and order placement.

## System diagram

```mermaid
flowchart TB
    UI["Browser · menu, chat and voice"]
    Client["External MCP client or judge"]
    subgraph Service["FastAPI service on Render"]
        REST["REST routes · /api"]
        Auth["Authentication and judge tokens"]
        Agent["Genie · chat state and consent gate"]
        MCP["MCP · 14 tools at /mcp"]
        Models["MiniLM ranking and FLAN-T5 questions"]
        Commerce["Commerce · menus, carts and orders"]
        Guards["Diet, allergens and text filtering"]
        Store["SQLAlchemy · transactions and audit"]
    end
    UI -->|"Cookies"| REST
    REST -->|"Server-sent events"| UI
    Client -->|"POST /api/eval/token"| Auth
    Client -->|"Bearer token"| MCP
    REST --> Auth
    MCP --> Auth
    REST -->|"Chat"| Agent
    Agent -->|"Local inference"| Models
    Agent -->|"Authenticated tool calls"| MCP
    Agent -->|"Eligible suggestions"| Commerce
    REST -->|"Direct edits"| Commerce
    MCP --> Commerce
    Commerce --> Guards
    Auth --> Store
    Agent -->|"Conversation state"| Store
    Commerce --> Store
    Store --> DB[("PostgreSQL on Render or local SQLite")]
    Agent -.->|"Optional shared locks"| Redis[("Redis")]
```

The browser can transcribe on device with Whisper Tiny or use its native speech service. Only a reviewed message enters the chat API. On Render, the agent calls the same authenticated MCP endpoint through the local port. External clients use HTTPS. The optional external model adapter is inactive in the public judge configuration.

## Data model

[SQLAlchemy models](app/db.py) define 12 tables. The diagram shows the keys and main relationships. Open the diagram in a separate tab to zoom in on individual columns. Solid and dashed relationships in the Mermaid ER diagram distinguish identifying and non-identifying relationships. The labels describe how the application uses the rows.

```mermaid
erDiagram
    users ||--o| carts : owns
    users ||..o{ carts : hosts
    users ||--o| cart_members : joins
    carts ||..o{ cart_members : includes
    carts ||--o{ cart_items : contains
    users ||--o{ cart_items : contributes
    restaurants ||..o{ dishes : lists
    dishes ||--o{ cart_items : supplies
    users ||..o{ login_sessions : authenticates
    users ||--o| chats : maintains
    users ||..o{ confirmations : previews
    users ||..o{ orders : places

    users {
        int id PK
        string email UK
        string password_hash
        string city
        string diet
        json allergens
        int budget
        string address_label
        float lat
        float lon
    }
    restaurants {
        string id PK
        string name
        string city
        string description
        float lat
        float lon
        int prep_minutes
        boolean is_open
    }
    dishes {
        string id PK
        string restaurant_id FK
        string name
        string description
        string cuisine
        int prep_minutes
        int price
        int spice
        string food_type
        boolean jain
        json allergens
    }
    carts {
        int user_id PK, FK
        int host_user_id FK
        string share_code UK
        string promo
        json allergens
    }
    cart_members {
        int user_id PK, FK
        int cart_id FK
        datetime joined_at
    }
    cart_items {
        int user_id PK, FK
        string dish_id PK, FK
        int added_by_user_id PK, FK
        int quantity
        string note
    }
    confirmations {
        string id PK
        int user_id FK
        string cart_hash
        json warnings
        datetime expires_at
        boolean used
    }
    orders {
        string id PK
        int user_id FK
        json snapshot
        datetime created_at
        boolean cancelled
    }
    chats {
        int user_id PK, FK
        json messages
        json state
    }
    login_sessions {
        string id PK
        int user_id FK
        string access_id
        string refresh_id
        datetime expires_at
        boolean revoked
    }
    promos {
        string code PK
        int minimum
        int percent
        int flat
        datetime expiry
    }
    audit_events {
        int id PK
        int user_id
        string source
        string action
        json detail
        datetime ts
    }
```

- **Group ownership.** The cart key is the owner's user ID. Its host field identifies who controls checkout. Each member has at most one membership. Both `cart_members.cart_id` and `cart_items.user_id` reference `carts.user_id`. A cart line is identified by owner, dish and contributor together. Two guests can add the same dish with different notes.
- **Logical links.** The application looks up `carts.promo` by `promos.code`. An audit event can record a user ID. Neither field has a database foreign key. Orders copy their item and price data into a JSON snapshot so history survives cart deletion and menu price changes.
- **Lifecycle.** A preview belongs to a user and records a digest of the current cart. Placement consumes the preview and clears the cart, group membership, items and other unused previews. The receipt and audit history remain. Tracking derives the stage from creation time and the cancellation flag.

## Design trade-offs

| Decision | Benefit | Cost and mitigation |
|---|---|---|
| Shared commerce functions behind REST and MCP | Both entry points use the same validation and prices. | Two transports need contract checks. Exercise both with the [HTTP tests](tests/test_http.py) and [judge smoke test](evals/judge_smoke.py). |
| Server checks and expiring previews | A changed cart, stale ID or missing acknowledgment cannot authorize an order. | External clients still control their own conversation. They must show the total and collect consent. |
| Constrained questions and local embeddings | Generated suggestions come from filtered names without a paid inference call. | Vocabulary and response variety are limited. Model downloads add startup time. Rules can take over if weights fail to load. |
| Snapshot receipts and JSON chat state | Past receipts preserve original prices and chat can resume without replaying every tool. | Cross-order analytics need JSON queries. Chat retains only the most recent 20 user and assistant messages. |
| SQLite locally and PostgreSQL on Render | Local setup needs no separate database service. PostgreSQL supports concurrent transactions. | SQLite serializes writers. Run concurrency checks against the deployment as well as local tests. |
| One worker with in-memory limits | The demo has no mandatory Redis dependency. | Restarts reset counters. Multiple workers need shared Redis throttling and locks. |
| Profile-only judge accounts | Reviewers can start with a clean cart without shared credentials. | Public traffic can create persistent test rows. Rate limits bound issuance. Switch to `JUDGE_MODE=off` after judging to stop new tokens. |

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

`agent.py` asks one question for an unclear request. A specific order starts a search. A request for suggestions can produce a question without editing the cart. The optional model receives tool descriptions, recent dialogue, the profile, and frequently ordered dishes. The default offline planner uses an English, Hindi and Hinglish vocabulary and IST meal slots. The optional streaming adapter emits text deltas and buffers fragmented tool calls. It retries rate limits twice before returning a fallback. Both planners can call the same MCP tools, for at most ten rounds per turn.

Genie stops on a successful preview. The browser displays the cart and warnings from the tool result. A later explicit yes uses the stored ID. A revision invalidates the gate. An over-budget or high-value order requires a separate second reply. No model-supplied ID or warning acknowledgment reaches placement through Genie.

The page restores up to 20 user and assistant messages through authenticated `GET /api/chat`. Preview summaries include the items and warnings. Confirmation IDs, gate state and raw tool traces stay out of the restored messages.

## Evaluation

`evals/offline.py` configures an isolated SQLite database and loopback port before loading the app. It clears the model key for the process. The pytest suite uses the same setup. `evals/run.py` creates a new account for each scenario, reads streamed tool results and checks receipts against both catalog files. No-order cases require a search and an empty final cart. The report lists individual failures and the command exits with an error if any case fails.

## Limits

- This is a simulator. It does not charge anyone, send orders to restaurants or verify ingredients. Keyword matching can miss aliases or produce false positives. Allergen metadata and text filtering alone cannot establish real-world food safety.
- MCP and REST clients can present a valid preview and warning acknowledgments without showing their conversation. Those clients must obtain consent themselves.
- With REDIS_URL set, per-account turns use renewable Redis locks and rate limits share Redis windows. Without Redis, use one worker. Configure `APP_ENV=production` for public environments.
- In standard production mode, token issuance requires `EVAL_ENABLED=1` and a matching private key. The contest service uses public judge mode with no admin key and no external inference key. This separate mode accepts profile-only requests even with `EVAL_ENABLED=0`. A configured admin key blocks anonymous issuance.
- Tool events stream as calls finish. Offline language support is phrase-based. Native browser speech may use an external recognition service. An optional dedicated worker runs quantized Whisper Tiny using WebAssembly. Model assets come from Hugging Face and the runtime from jsDelivr. In this mode the app decodes captured audio to 16 kHz in the browser and releases the stream before inference. The chat API receives only the reviewed message after Send. There is no server audio storage. Voice sessions cancel stale callbacks and time out.
- In the deployed rules planner, MiniLM ranks eligible menu names after search and before adding an item. The server enforces diet, prices and confirmation. An unavailable model falls back to rules. The final model field identifies FLAN-T5 questions, MiniLM order ranking or rule-only responses. The generation metadata records any shortlist ranking.
- The [hosted judge evaluation](evals/judge-hybrid-organizer-results.md) exercised Render, PostgreSQL and self-hosted inference. The speech test used a virtual microphone. It does not measure physical microphone quality or accent accuracy. The optional external provider has no live benchmark here.

## Menu question generation

The self-hosted path runs quantized FLAN-T5 Small on CPU. The encoder reads a short request, meal slot and eligible names. The decoder selects tokens within a grammar of questions built from up to eight distinct menu items and four openings. It skips forced tokens. The resulting question cannot specify a price, claim success or call a tool. This is constrained language generation, with no fine-tuning. Model files are pinned and checked before use.

MiniLM caches only menu embeddings, excludes unavailable requested flavors and sizes, and shortlists five candidates for broader suggestion requests. When enough alternatives exist, a new request skips the last pair of dish families. The next turn may select a name or ordinal. The agent checks the stored ID against fresh search results before updating the cart. A new question clears pending order confirmation. Inference uses a single generation slot with a rules fallback.

The judge endpoint creates ordinary users with no existing orders and no refresh cookie. Render self-calls use authenticated loopback MCP. External clients continue to use the public HTTPS endpoint. See [deployment controls](README.md#judge-access-settings) for switches and quotas.
