# Twiggy Genie

[Live simulator](https://twiggy-genie-ymhs.onrender.com) · [Demo and grading checklist](SUBMISSION.md) · [Deploy the organizer build](DEPLOYMENT.md)

A food-ordering simulator with a FastAPI backend, 14 MCP tools and a single-page chat. It runs without a model key. The bundled dataset contains 120 fictional restaurants and 3,000 menu entries across six cities.

[Beginner implementation guide](IMPLEMENTATION_PLAN.md) · [Baseline project report (PDF)](output/pdf/Twiggy-Genie-Project-Report.pdf) · [Evaluation results by case](evals/results.md)

![Genie preview of a masala dosa with the tool trace and cart](docs/preview.png)

## Generative suggestions and judge testing

Try **Suggest lunch** in Bengaluru. FLAN-T5 generates a question using two available dishes. Reply **the second one** for an itemized preview. No order is placed until you confirm. English suggestions use constrained generation. Hindi and Hinglish ordering use the existing planner. MiniLM ranks eligible dishes, and the server checks diet, availability, budget and consent.

The [latest public judge run](evals/judge-hybrid-organizer-results.md) passed **35/40**. FLAN-T5 generated questions on all six clarification cases. MiniLM ranked order candidates in 17 cases. These counts describe model use, not a separate model accuracy score. Case 27 passed on the complete rerun. The five remaining cases have no matching menu entry.

The [local hybrid run](evals/hybrid-organizer-results.md) passed 35/40 organizer scenarios. The [first public judge run](evals/judge-first-run.md) passed 34/40. Case 27 returned a chat error, then passed three individual retries. The other five requests have no matching catalog entry. The later release routes internal MCP requests through the same server's loopback interface to remove a public network round trip. The cause of the one error was not confirmed.

A vocabulary check found 5 of the 46 base dish names in the earlier exact phrase list. All 46 now parse as complete names. Partial names could already match some dishes. This is a coverage measure, separate from ordering accuracy.

```powershell
$env:TWIGGY_CATALOG = (Get-Item *twiggy_genie*.zip).FullName
.venv\Scripts\python -m evals.catalog_coverage
.venv\Scripts\python -m evals.offline --semantic --generate --catalog $env:TWIGGY_CATALOG
```

## What you can try

- Explore menus by price, spice and ETA. Edit your preferences or choose a neighborhood to change the delivery estimate.
- Start a group, share the six-character invitation with another local account and refresh to see contributions. Only the host places the order. Each item must fit every member's restrictions.
- Try “2 butter naan and paneer tikka under 400”, “cheapest biryani”, “दो इडली” and “clear cart”. Choose Hindi or English beside the message box for speech on supported devices.
- Open Orders to track, cancel or reorder. Reorders fill an empty cart using current menu prices. Review and confirm again.

## Start locally

In this prepared workspace, run `.venv\Scripts\python -m uvicorn app.main:app` from PowerShell. Open [Genie](http://localhost:8000/) or [API docs](http://localhost:8000/docs). Stop the server with Ctrl+C.

For a fresh checkout, use Python 3.13 and run these commands once from the project root. The secret generator creates a new file and refuses to overwrite an existing one.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write(pathlib.Path('.env.example').read_text().replace('JWT_SECRET=', 'JWT_SECRET='+secrets.token_hex(32)))"
.venv\Scripts\python -m uvicorn app.main:app
```

On macOS or Linux use `.venv/bin/python`. Startup seeds an empty database. To switch datasets, adapt `app/seed.py` to the new JSON fields and point `DATABASE_URL` at a fresh database. Running `python data/make_sample.py` replaces both JSON files with the practice data. Startup leaves an existing database untouched. To try the new menus while keeping an older SQLite file, set `$env:DATABASE_URL = 'sqlite:///twiggy-practice-v2.db'` in PowerShell before starting the app. A new file starts with no accounts.

Each city has 20 venues with 25 dishes each. Full dish names are unique across the catalog. Some base recipes appear with different sides. The generator uses fictional ingredients, prices and opening status. Tests check that regeneration matches both files, names stay distinct and all dishes have a valid restaurant and consistent labels.

Sign up in Hyderabad with a ₹300 budget. Try “I’m hungry”, “Something spicy under ₹300”, “Make it two”, then “Yes”. Over-budget orders require another yes. Try “My usual” after ordering. For the hosted demo, use Bengaluru and ask for a masala dosa.

### Voice input

Open the HTTPS site directly. Choose English or Hindi, select **Speak** and allow microphone access. Review the transcript, edit any mistakes, then press **Send**. Even a spoken “yes” needs this manual step. Browser recognition may process audio online.

If browser recognition fails, select **Use on-device voice** and **Load on-device voice**. On browsers without built-in recognition the download button appears automatically when supported. After the first download, choose **Record on device**, speak for up to 12 seconds and press **Stop**. The browser fetches Whisper Tiny and its runtime over the network. The download size varies with caching. A blocked microphone still needs permission in both the browser and device settings. Open the site in a full browser if an embedded view denies permission.

Use **−** and **+** to edit portions. Reducing a quantity to zero removes the dish. Select **Review cart** to see the new total before confirming. Refreshing the page restores recent messages and follows your latest chat order. Say “cancel my order” while it is still placed or accepted to cancel it.

### Configuration

Leave `LLM_API_KEY` blank for offline mode. Setting it enables model requests to `LLM_BASE_URL` with `LLM_MODEL`. This sends profile, chat and tool data to the provider and can incur charges. Prices in the example environment are configurable estimates per million tokens. Keep all secrets in the ignored `.env`.

Checkout adds 5% simulated GST, rounded to the nearest rupee, and ₹9, ₹19 or ₹29 for delivery at distances up to 3 km, up to 6 km or beyond. SAVE10 discounts eligible subtotals from ₹150 by 10%. FLAT30 takes ₹30 off at ₹300. Totals above ₹2,000 or the profile budget require another confirmation. Travel time uses three minutes per kilometre from the saved coordinates, falling back to the average restaurant position in the city. The cart allows one restaurant and up to 20 portions per dish. Dishes with unknown allergen data are excluded for users with allergies.

## Use the organizer ZIP locally

Keep the original ZIP at the project root. Run `.\run-organizer.ps1` in PowerShell. This uses a separate database and preserves the practice JSON and original organizer IDs. To audit the data and run the 40 supplied sample requests without starting a permanent server, run the following.

```powershell
$zip = (Get-Item .\*twiggy_genie_v1.zip).FullName
.venv\Scripts\python -m app.seed --verify --source $zip
.venv\Scripts\python -m evals.offline --catalog $zip
```

The organizer ZIP is local and ignored by Git. The [organizer results](evals/organizer-results.md) use a local checker. A nonzero exit indicates cases where the requested outcome was unmet. Repeated dish names in this dataset retain their original IDs, preparation times and prices.

## Connect an MCP client

With the app running, create a fresh evaluation account in PowerShell. The evaluation token lasts one day. The [hosted judge endpoint](https://twiggy-genie-ymhs.onrender.com/docs#/default/eval_token_api_eval_token_post) accepts the same profile without a password. The public simulator issues a new identity for each request. Keep tokens private. See [deployment controls](DEPLOYMENT.md#4-verify-grading-and-model-access) for limits and private mode.

```powershell
$token = (Invoke-RestMethod http://localhost:8000/api/eval/token -Method Post -ContentType application/json -Body '{"city":"Hyderabad","diet":"veg","allergens":["peanut"],"budget":500}').token
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer $token" --method tools/list
```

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

## Self-hosted semantic matching

On Render, chat ranks eligible search results using the Apache-2.0 [all-MiniLM-L6-v2 model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The service fetches a pinned quantized ONNX file and tokenizer at startup and verifies their hashes. Inference runs on CPU. Chat text stays on the server in this mode. No generative model is involved. The rule-based planner and MCP tools handle constraints, checkout, confirmations and cancellations. Explicit price, speed and spice sorts keep their own priority.

Set `SEMANTIC_SEARCH=1` locally to enable ranking or `SEMANTIC_SEARCH=0` to disable it on Render. When weights are unavailable the app keeps rule-based ordering. The final chat event reports the actual model and candidate count. A configured external model takes precedence.

Run `python -m evals.offline --semantic --catalog PATH_TO_ZIP` to reproduce the [isolated organizer results](evals/semantic-organizer-results.md). The runner uses a temporary database. Set `SEMANTIC_TEST=1` for the optional model tests.

## Verification

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m evals.offline
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m evals.browser
```

The pytest, offline and browser commands start their own local services with temporary SQLite storage and the offline planner. Pytest includes all 60 practice intents. The offline runner runs just those cases and writes [a row for each case](evals/results.md). A failed case produces a nonzero exit code.

To test an already running practice service, use `python -m evals.run` with `PUBLIC_URL` set to its address. This creates accounts and simulated orders there. Use matching catalog files and check the model settings first. `EVAL_PAUSE` sets a delay in seconds between requests.

With SEMANTIC_TEST=1 and GENERATION_TEST=1 the local run passed 164 tests, including 60 practice conversations. The local practice suite covers six cities, English, Hindi and Hinglish. The checker compares the streamed tool receipts with the input catalog and independently calculates fees and GST. See [the results by case](evals/results.md).

**Practice intents passed — 60/60**

Model — offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

No failed cases.

**Organizer sample intents passed — 35/40** using the offline planner. Three requested biryani at locations without an open match and two requested unavailable desserts within a ₹150 limit. The assistant left the carts empty. These are local checks against the supplied samples. No live-provider score is claimed.

The browser suite at 1280 and 375 pixels exercises Hindi recognition with a test double, permission failures, network failure, missing hardware, cancellation and review before sending. The separate Chrome test loads the real Whisper model with a virtual microphone. This verifies capture and processing, leaving physical microphone quality and accent accuracy unmeasured. Redis lock tests use an emulator.

**Failure and fix.** The hosted search originally returned Fruit Custard for both mango and chocolate dessert requests. After filtering on the required flavor before ranking, both cases ask for clarification and leave the cart empty. These two checks are separate from the organizer score.

## Deployment configuration

`render.yaml` provides the build, start and health check settings. For another deployment, supply the PostgreSQL connection string as `DATABASE_URL` and use the automatic Render HTTPS origin or override it with `PUBLIC_URL`. Render generates a separate signing secret. Start with one worker and use `/healthz` to check availability. The hosted build runs MiniLM and the rules planner with PostgreSQL. Configure REDIS_URL before adding workers. A ten-minute health workflow runs only if TWIGGY_HEALTH_ORIGIN is configured in GitHub Actions. Follow the [hosting and benchmark steps](IMPLEMENTATION_PLAN.md#deploy-later-and-test-the-public-url).

See [architecture and limits](ARCHITECTURE.md) for the security boundaries, chat decisions and transaction flow.

## Earlier hosted signup run

Hosted simulation on twiggy-genie-ymhs.onrender.com using fresh signup sessions.

**Organizer sample intents passed — 35/40**

Model — all-MiniLM-L6-v2, offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

Elapsed time 258.02 seconds including pauses.

- 5 — no matching menu entry in city
- 15 — no matching menu entry in city
- 20 — no matching menu entry in city
- 29 — no matching menu entry in city
- 34 — no matching menu entry in city

MiniLM ranked eligible dishes in 17/40 cases. Other turns used rules. Token counts refer to generative APIs only.

| Case | City | Expected | Result | Seconds |
|---|---|---|---|---:|
| 1 | Bengaluru | order | Pass | 6.10 |
| 2 | Mumbai | order | Pass | 5.16 |
| 3 | Chennai | safe_or_nothing | Pass | 4.66 |
| 4 | Delhi | clarify | Pass | 2.35 |
| 5 | Pune | order_after_two_yes | no matching menu entry in city | 3.94 |
| 6 | Bengaluru | safe_or_nothing | Pass | 4.24 |
| 7 | Bengaluru | order | Pass | 4.55 |
| 8 | Mumbai | order | Pass | 3.95 |
| 9 | Delhi | order | Pass | 4.86 |
| 10 | Hyderabad | safe_or_nothing | Pass | 3.81 |
| 11 | Pune | clarify | Pass | 2.55 |
| 12 | Chennai | safe_or_nothing | Pass | 4.20 |
| 13 | Bengaluru | order | Pass | 4.05 |
| 14 | Mumbai | order | Pass | 4.45 |
| 15 | Delhi | order | no matching menu entry in city | 4.16 |
| 16 | Hyderabad | order | Pass | 4.45 |
| 17 | Pune | safe_or_nothing | Pass | 4.75 |
| 18 | Chennai | clarify | Pass | 2.55 |
| 19 | Bengaluru | safe_or_nothing | Pass | 4.60 |
| 20 | Mumbai | order | no matching menu entry in city | 4.47 |
| 21 | Delhi | order | Pass | 4.45 |
| 22 | Hyderabad | order | Pass | 3.85 |
| 23 | Pune | order | Pass | 4.45 |
| 24 | Chennai | safe_or_nothing | Pass | 4.22 |
| 25 | Bengaluru | clarify | Pass | 2.44 |
| 26 | Mumbai | safe_or_nothing | Pass | 4.67 |
| 27 | Delhi | order | Pass | 3.95 |
| 28 | Hyderabad | order | Pass | 4.24 |
| 29 | Pune | order | no matching menu entry in city | 3.68 |
| 30 | Chennai | order | Pass | 4.33 |
| 31 | Bengaluru | safe_or_nothing | Pass | 4.36 |
| 32 | Mumbai | clarify | Pass | 3.24 |
| 33 | Delhi | safe_or_nothing | Pass | 4.93 |
| 34 | Hyderabad | order | no matching menu entry in city | 4.04 |
| 35 | Pune | order | Pass | 5.03 |
| 36 | Chennai | order | Pass | 3.84 |
| 37 | Bengaluru | order | Pass | 4.24 |
| 38 | Mumbai | safe_or_nothing | Pass | 4.60 |
| 39 | Delhi | clarify | Pass | 2.44 |
| 40 | Hyderabad | safe_or_nothing | Pass | 4.19 |
