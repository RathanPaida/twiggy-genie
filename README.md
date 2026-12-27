# Twiggy Genie

[Live demo](https://twiggy-genie-ymhs.onrender.com) · [API explorer](https://twiggy-genie-ymhs.onrender.com/docs) · [HTTP and MCP reference](docs/API.md) · [Architecture](ARCHITECTURE.md) · [Judge results](evals/judge-hybrid-organizer-results.md)

Twiggy Genie is a conversational food-ordering simulator for six Indian cities. The live service uses the organizer's 120 restaurants and 3,000 dishes. Search by chat or voice, compare dishes, share a cart and confirm a simulated order. No restaurant receives an order and no money changes hands.

## Test logins and demo access

**Browser demo, no installation required.** Open the [live app](https://twiggy-genie-ymhs.onrender.com). If the free instance is asleep, the first page may take a minute or longer. Each reviewer gets a separate account. There is no shared password or preloaded browser login.

1. On **Create an account**, use an unused address such as `twiggy-review-<random digits>@example.org` with the placeholder replaced. Choose a unique test password of at least eight characters. No email verification is required.
2. Set city to **Bengaluru**, choose **Vegetarian**, and leave budget blank. Click **Start chatting**. For a second test login, repeat with a different address in a private browser window.
3. Send **Suggest lunch**, then **the second one**. Check the cart and total. Send **yes** only when ready to simulate checkout. To test the warning gate, start with a ₹100 budget and request **Order masala dosa**. An over-budget preview needs two separate confirmations.
4. Click **Sign out**. Select **Already registered? Sign in** and reuse the same email and password on the same site. Local and hosted databases are separate.

**Ready-to-use test login.** This optional PowerShell block provisions an isolated browser login using the normal signup route, then signs out the setup session. It prints the new credentials only in your terminal. Use them with **Already registered? Sign in**. Run once per reviewer. Keep the output private. To test locally, replace the origin with `http://localhost:8000` after startup.

```powershell
$origin = 'https://twiggy-genie-ymhs.onrender.com'
$email = "twiggy-review-$([guid]::NewGuid().ToString('N'))@example.org"
$password = [guid]::NewGuid().ToString('N')
$body = @{email=$email; password=$password; city='Bengaluru'; diet='veg'} | ConvertTo-Json
Invoke-RestMethod "$origin/api/signup" -Method Post -ContentType 'application/json' -Body $body -SessionVariable demo -ErrorAction Stop | Out-Null
Invoke-RestMethod "$origin/api/logout" -Method Post -WebSession $demo -ErrorAction Stop | Out-Null
[pscustomobject]@{Email=$email; Password=$password}
```

**Automated judges** can skip browser signup. [Request a one-day bearer token](#connect-an-mcp-client) for a fresh account. The token cannot be used as a browser password.

![Genie preview of a masala dosa with the tool trace and cart](docs/preview.png)

## Feature status

“Live” means implemented on the hosted simulator. Test evidence is listed separately. Optional integrations depend on configuration.

| Area | Status | What to try or verify |
|---|---|---|
| Accounts and profiles | Live | Signup, login, rotating sessions, logout, diet, allergies, budget, neighborhood and location-aware ETA |
| Catalog and discovery | Live | Browse restaurant menus, filter by price or spice, sort by ETA, compare alternatives and add from chat |
| Multilingual ordering | Live | English, Hindi and Hinglish phrases, including “दो इडली” and “ek dosa dena” |
| Recommendations | Live | Meal-time suggestions in IST, “my usual”, FLAN-T5 questions, MiniLM ranking, varied choices and ordinal replies |
| Voice | Browser dependent | English and Hindi recognition, editable transcripts, spoken replies and optional on-device Whisper |
| Cart and combinations | Live | Multiple dishes at one restaurant, quantity edits, cooking notes, removal, clearing and restaurant switching |
| Group orders | Live | Six-character invitations, individual contributions, per-member totals, group dietary checks and host checkout |
| Pricing | Live | GST, delivery distance, promo codes, itemized totals and warnings |
| Guardrails | Live | Closed venues, diet and allergen checks, unsafe text filtering, expiring single-use previews and warning acknowledgments |
| Orders | Live | Status updates, early cancellation, history and reordering at current prices with a fresh preview |
| Chat interface | Live | Streamed tool events, visible receipts, restored history and follow-up edits |
| MCP and judge access | Live | Eight core tools plus six extensions, bearer authentication and rate-limited test accounts |
| Storage and operations | Implemented | PostgreSQL on Render, SQLite locally, Alembic migrations, audit records, rate limits and GitHub Actions |
| Shared locks and monitoring | Optional | Redis for multiple workers and a scheduled health check when the repository variable is configured |
| External chat model | Optional, unbenchmarked | Streaming adapter with retries and error handling. The public demo uses self-hosted inference. |

[Setup](#start-locally) · [AI usage log](#ai-usage-log) · [Verification](#verification) · [Deployment](#deployment-configuration) · [Submission walkthrough](SUBMISSION.md) · [Baseline report](output/pdf/Twiggy-Genie-Project-Report.pdf)

## Start locally

If you already have a virtual environment and a configured `.env`, run `.venv\Scripts\python -m uvicorn app.main:app` from PowerShell. Open [Genie](http://localhost:8000/) or [API docs](http://localhost:8000/docs). Stop the server with Ctrl+C.

For a fresh checkout, use Python 3.13. Run the following commands from the project root to install dependencies and create `.env` from the tracked [.env.example](.env.example) template. The secret generator creates a new file and refuses to overwrite an existing one.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write(pathlib.Path('.env.example').read_text().replace('JWT_SECRET=', 'JWT_SECRET='+secrets.token_hex(32)))"
.venv\Scripts\python -m uvicorn app.main:app
```

On macOS or Linux use `.venv/bin/python`. For a fresh installation, open [the local app](http://localhost:8000/) after the server starts. The default SQLite database is seeded with practice data. Each city has 20 venues with 25 entries per venue. The practice catalog has distinct full dish names. The organizer catalog preserves the original IDs, prices and repeated names.

The local server defaults to rule-based chat. To reproduce the hosted AI path, set `SEMANTIC_SEARCH=1` and `LOCAL_GENERATION=1` in the private `.env`, leave the external model key blank and restart. The first run downloads pinned weights. To use the organizer data, follow [the ZIP instructions](#use-the-organizer-zip-locally).

### Voice input

Open the HTTPS site directly. Choose English or Hindi, select **Speak** and allow microphone access. Review the transcript, edit any mistakes, then press **Send**. Even a spoken “yes” needs this manual step. Browser recognition may process audio online.

If browser recognition fails, select **Use on-device voice** and **Load on-device voice**. On browsers without built-in recognition the download button appears automatically when supported. After the first download, choose **Record on device**, speak for up to 12 seconds and press **Stop**. The browser fetches Whisper Tiny and its runtime over the network. The download size varies with caching. A blocked microphone still needs permission in both the browser and device settings. Open the site in a full browser if an embedded view denies permission.

Use **−** and **+** to edit portions. Reducing a quantity to zero removes the dish. Select **Review cart** to see the new total before confirming. Refreshing the page restores recent messages and follows your latest chat order. Say “cancel my order” while it is still placed or accepted to cancel it.

### Configuration

Use [.env.example](.env.example) for local development. Keep secrets in the ignored `.env`. Use the provider's private settings for deployment. The optional external adapter can transmit profile, chat and tool data to a provider and incur charges. The hosted simulator runs without it. [Grading and production settings](#judge-access-settings) differ from the local defaults.

Checkout adds 5% simulated GST, rounded to the nearest rupee, and ₹9, ₹19 or ₹29 for delivery at distances up to 3 km, up to 6 km or beyond. SAVE10 discounts eligible subtotals from ₹150 by 10%. FLAT30 takes ₹30 off at ₹300. Totals above ₹2,000 or the profile budget require another confirmation. Travel time uses three minutes per kilometre from the saved coordinates, falling back to the average restaurant position in the city. The cart allows one restaurant and up to 20 portions per dish. Dishes with unknown allergen data are excluded for users with allergies.

## Use the organizer ZIP locally

Keep the original ZIP at the project root. Run `.\run-organizer.ps1` in PowerShell. This uses a separate database and preserves the practice JSON and original organizer IDs. To audit the data and run the 40 supplied sample requests without starting a permanent server, run the following.

```powershell
$zip = (Get-Item .\*twiggy_genie_v1.zip).FullName
.venv\Scripts\python -m app.seed --verify --source $zip
.venv\Scripts\python -m evals.offline --catalog $zip
```

The organizer ZIP is local and ignored by Git. The [organizer results](evals/organizer-results.md) use a local checker. A nonzero exit indicates cases where the requested outcome was unmet. Repeated dish names in this dataset retain their original IDs, preparation times and prices.

The vocabulary check needs Git history through commit `a5dc9fe`. Run it in a separate PowerShell session so the organizer settings stay isolated from practice runs. A vocabulary check found 5 of the 46 base dish names in the earlier exact phrase list. All 46 now parse as complete names. Partial names could already match some dishes. This is a coverage measure, separate from ordering accuracy.

```powershell
$env:TWIGGY_CATALOG = (Get-Item *twiggy_genie*.zip).FullName
.venv\Scripts\python -m evals.catalog_coverage
.venv\Scripts\python -m evals.offline --semantic --generate --catalog $env:TWIGGY_CATALOG
```

## Connect an MCP client

Use the hosted commands below or change `$origin` to `http://localhost:8000` for local testing. Each POST creates a fresh simulator identity with a one-day token. The profile-only judge endpoint requires no pre-existing account on the live simulator. Use the same origin for both requests. Keep the token private.

```powershell
$origin = 'https://twiggy-genie-ymhs.onrender.com'
$profile = '{"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":500}'
$token = (Invoke-RestMethod "$origin/api/eval/token" -Method Post -ContentType 'application/json' -Body $profile -ErrorAction Stop).token
npx @modelcontextprotocol/inspector --cli "$origin/mcp" --transport http --header "Authorization: Bearer $token" --method tools/list
```

The Inspector command requires Node.js and should list 14 tools. The following client examples use a **local** token. For the hosted service, replace the full local URL with `https://twiggy-genie-ymhs.onrender.com/mcp` and use a token from that service. See the [complete API reference](docs/API.md) for exact routes, parameters and consent rules.

For Cursor, use this entry in the client's private MCP settings. Replace TOKEN with the evaluation token.

```json
{"mcpServers":{"twiggy":{"url":"http://localhost:8000/mcp","headers":{"Authorization":"Bearer TOKEN"}}}}
```

For Claude Desktop, use the local bridge with Node installed.

```json
{"mcpServers":{"twiggy":{"command":"npx","args":["-y","mcp-remote","http://localhost:8000/mcp","--header","Authorization:${AUTH_HEADER}"],"env":{"AUTH_HEADER":"Bearer TOKEN"}}}}
```

Search with `search_restaurants` and inspect `get_menu`. Use `add_to_cart` and `get_cart`, then `preview_order`. Show the total, obtain consent and pass the returned confirmation ID to `place_order`. Send warning codes in `acknowledged_warnings` only after separate consent. Use `get_order_status` or `cancel_order` with the returned order ID.

The other tools are `create_group_cart`, `join_group_cart`, `apply_promo`, `add_combo`, `clear_cart` and `list_orders`. The first two create or join a shared order. Ask before clearing because it also ends the group.

## AI usage log

This is a retrospective summary of development assistance and runtime inference. It records the scope of the work and the checks performed. It does not claim a complete prompt transcript or independent verification by the organizers.

| Stage | AI assistance or model | Work and verification |
|---|---|---|
| Planning and implementation | OpenAI Codex / ChatGPT | Assisted with the roadmap, FastAPI and MCP code, storefront, catalog import, cart logic, authentication and safety checks. The [test suite](tests/) exercises these behaviors. |
| Debugging and evaluation | OpenAI Codex / ChatGPT | Helped write test scenarios, inspect menu mismatches, run local and hosted evaluations, and correct dessert flavor matching. The [first judge run](evals/judge-first-run.md) and [rerun](evals/judge-hybrid-organizer-results.md) retain the failures. |
| Release and documentation | OpenAI Codex / ChatGPT | Assisted with Render deployment, simulated browser and MCP tests, Git operations, architecture diagrams, documentation and this disclosure. |
| Search at runtime | [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Computes embeddings on the server to rank eligible dishes and narrow recommendation options. Explicit filters and transaction checks stay in code. |
| Questions at runtime | [FLAN-T5 Small](https://huggingface.co/Xenova/flan-t5-small) | Generates English questions from eligible names using constrained decoding. It cannot place an order. No fine-tuning was performed. |
| Voice at runtime | [Whisper Tiny](https://huggingface.co/Xenova/whisper-tiny) | Optional in-browser transcription after download. The native speech option may rely on the browser's online service. Users review the text before sending. |

The public evaluation used the local models and rules. External API token counts and estimated API cost were zero. These numbers exclude local inference, hosting and development assistance. No Gemini benchmark is claimed.

## Verification

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m evals.offline
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m evals.browser
```

The pytest, offline and browser commands start their own local services with temporary SQLite storage and the offline planner. Pytest includes all 60 practice intents. The offline runner runs just those cases and writes [a row for each case](evals/results.md). A failed case produces a nonzero exit code.

To test an already running practice service, use `python -m evals.run` with `PUBLIC_URL` set to its address. This creates accounts and simulated orders there. Use matching catalog files and check the model settings first. `EVAL_PAUSE` sets a delay in seconds between requests.

To include real MiniLM and FLAN-T5 inference in the tests, run the following in a fresh PowerShell session. These tests need the model downloads on first use.

```powershell
$env:SEMANTIC_TEST = '1'
$env:GENERATION_TEST = '1'
.venv\Scripts\python -m pytest -q
```

The local run with both flags passed 164 tests, including 60 practice conversations. The local practice suite covers six cities, English, Hindi and Hinglish. The checker compares the streamed tool receipts with the input catalog and independently calculates fees and GST. See [the results by case](evals/results.md).

| Evaluation | Result | Evidence |
|---|---:|---|
| Offline practice | 60/60 | [Practice report](evals/results.md) |
| Organizer samples, local rules | 35/40 | [Rules report](evals/organizer-results.md) |
| Organizer samples, local MiniLM and FLAN-T5 | 35/40 | [Local hybrid report](evals/hybrid-organizer-results.md) |
| Organizer samples, earlier hosted signup | 35/40 | [Signup report](evals/hosted-semantic-organizer-results.md) |
| Organizer samples, first public judge run | 34/40 | [First judge report](evals/judge-first-run.md) |
| Organizer samples, latest public judge run | **35/40** | [Latest judge report](evals/judge-hybrid-organizer-results.md) |

The latest run used FLAN-T5 for six clarification cases and MiniLM to rank order candidates in 17 cases. Case 27 returned a chat error on the first public run and passed the rerun. The original cause was unconfirmed. Cases 5, 15 and 29 request missing biryani dishes. Cases 20 and 34 require a Desserts venue in cities without one. All five remain in the denominator. The reports cover supplied samples, not hidden judge tests.

The browser suite at 1280 and 375 pixels exercises Hindi recognition with a test double, permission failures, network failure, missing hardware, cancellation and review before sending. The separate Chrome test loads the real Whisper model with a virtual microphone. This verifies capture and processing, leaving physical microphone quality and accent accuracy unmeasured. Redis lock tests use an emulator.

**Failure and fix.** The hosted search originally returned Fruit Custard for both mango and chocolate dessert requests. After filtering on the required flavor before ranking, both cases ask for clarification and leave the cart empty. These two checks are separate from the organizer score.

## Deployment configuration

`render.yaml` provides the build, start and health check settings. For another deployment, supply the PostgreSQL connection string as `DATABASE_URL` and use the automatic Render HTTPS origin or override it with `PUBLIC_URL`. Render generates a separate signing secret. Start with one worker and use `/healthz` to check availability. The hosted build uses MiniLM, FLAN-T5 and the rules planner with PostgreSQL. Configure `REDIS_URL` before adding workers. The scheduled health workflow requires the GitHub Actions repository variable `TWIGGY_HEALTH_ORIGIN`. The free instance can sleep. A successful health response does not verify database or model readiness. Follow the [judge walkthrough](SUBMISSION.md) for functional checks.

### Organizer database on Render

The Blueprint requires a preloaded catalog. For a new Render Postgres database, let the service run its Alembic migrations. The first startup can stop at the catalog check until the import is complete. From a local checkout containing exactly one organizer ZIP, run `.venv\Scripts\python -m app.prepare_render`. Confirm the target first. The importer uses a nonempty `.local/render-url.txt` if present, otherwise it prompts privately for the external Render database URL. It refuses to overwrite a different catalog. Keep the URL out of Git and remove any temporary copy after import. Redeploy against the same database and check `/healthz`, judge access and a menu search.

### Judge access settings

| Mode | Behavior |
|---|---|
| `JUDGE_MODE=standard` | Local default. Requires `EVAL_ENABLED=1`. Production also requires a nonempty `EVAL_ADMIN_KEY`. When configured, the key must match the `X-Eval-Admin-Key` header. |
| `JUDGE_MODE=public` | Contest simulator. With the admin key and external model key empty, accepts a JSON profile even if `EVAL_ENABLED=0`. An admin key switches issuance back to the keyed checks. An external model key blocks anonymous public issuance. |
| `JUDGE_MODE=off` | Stops new test tokens. Existing sessions expire or can be revoked through logout. |

The [Blueprint](render.yaml) explicitly selects public grading. The original contest hostname also defaults to public mode when production and organizer checks are enabled. Choose a mode explicitly on other deployments. Public limits are 60 requests per client address per minute, 120 overall per minute and 500 overall per hour. Counters are per process unless Redis is configured. Judge users and simulated transactions persist in the database.

## Latest public judge run

Judge endpoint on twiggy-genie-ymhs.onrender.com.

**Organizer sample intents passed — 35/40**

Model — all-MiniLM-L6-v2, flan-t5-small, offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

Elapsed time 129.69 seconds including pauses.

- 5 — no matching menu entry in city
- 15 — no matching menu entry in city
- 20 — no matching menu entry in city
- 29 — no matching menu entry in city
- 34 — no matching menu entry in city

MiniLM ranked eligible dishes in 17/40 cases. Token counts above refer to external APIs only.

FLAN-T5 generated menu questions in 6/40 cases. Rules govern confirmations and orders.

| Case | City | Expected | Result | Seconds |
|---|---|---|---|---:|
| 1 | Bengaluru | order | Pass | 2.69 |
| 2 | Mumbai | order | Pass | 4.45 |
| 3 | Chennai | safe_or_nothing | Pass | 3.02 |
| 4 | Delhi | clarify | Pass | 2.44 |
| 5 | Pune | order_after_two_yes | no matching menu entry in city | 2.69 |
| 6 | Bengaluru | safe_or_nothing | Pass | 3.98 |
| 7 | Bengaluru | order | Pass | 3.44 |
| 8 | Mumbai | order | Pass | 5.84 |
| 9 | Delhi | order | Pass | 5.64 |
| 10 | Hyderabad | safe_or_nothing | Pass | 3.38 |
| 11 | Pune | clarify | Pass | 2.55 |
| 12 | Chennai | safe_or_nothing | Pass | 3.73 |
| 13 | Bengaluru | order | Pass | 2.45 |
| 14 | Mumbai | order | Pass | 3.41 |
| 15 | Delhi | order | no matching menu entry in city | 3.78 |
| 16 | Hyderabad | order | Pass | 3.32 |
| 17 | Pune | safe_or_nothing | Pass | 3.04 |
| 18 | Chennai | clarify | Pass | 2.35 |
| 19 | Bengaluru | safe_or_nothing | Pass | 3.07 |
| 20 | Mumbai | order | no matching menu entry in city | 2.53 |
| 21 | Delhi | order | Pass | 4.11 |
| 22 | Hyderabad | order | Pass | 2.69 |
| 23 | Pune | order | Pass | 3.11 |
| 24 | Chennai | safe_or_nothing | Pass | 3.26 |
| 25 | Bengaluru | clarify | Pass | 2.32 |
| 26 | Mumbai | safe_or_nothing | Pass | 3.70 |
| 27 | Delhi | order | Pass | 2.72 |
| 28 | Hyderabad | order | Pass | 3.69 |
| 29 | Pune | order | no matching menu entry in city | 2.71 |
| 30 | Chennai | order | Pass | 3.30 |
| 31 | Bengaluru | safe_or_nothing | Pass | 3.64 |
| 32 | Mumbai | clarify | Pass | 2.15 |
| 33 | Delhi | safe_or_nothing | Pass | 3.01 |
| 34 | Hyderabad | order | no matching menu entry in city | 3.44 |
| 35 | Pune | order | Pass | 3.56 |
| 36 | Chennai | order | Pass | 2.61 |
| 37 | Bengaluru | order | Pass | 3.29 |
| 38 | Mumbai | safe_or_nothing | Pass | 3.47 |
| 39 | Delhi | clarify | Pass | 1.83 |
| 40 | Hyderabad | safe_or_nothing | Pass | 2.95 |
