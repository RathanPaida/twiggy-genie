# Twiggy Genie

A local food-ordering simulator with a FastAPI backend, eight MCP tools and a single-page chat. It runs without a model key. The bundled dataset contains 120 fictional restaurants and 3,000 menu entries across six cities.

[Project status and next steps (PDF)](output/pdf/Twiggy-Genie-Project-Report.pdf) ? [Evaluation results by case](evals/results.md)

![Genie preview of a masala dosa with the tool trace and cart](docs/preview.png)

## Start locally

In this prepared workspace, run `.venv\Scripts\python -m uvicorn app.main:app` from PowerShell. Open [Genie](http://localhost:8000/) or [API docs](http://localhost:8000/docs). Stop the server with Ctrl+C.

For a fresh checkout, use Python 3.13 and run these commands once from the project root. The secret generator creates a new file and refuses to overwrite an existing one.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write(pathlib.Path('.env.example').read_text().replace('JWT_SECRET=', 'JWT_SECRET='+secrets.token_hex(32)))"
.venv\Scripts\python -m uvicorn app.main:app
```

On macOS or Linux use `.venv/bin/python`. Startup seeds an empty database. To switch datasets, adapt `app/seed.py` to the new JSON fields and point `DATABASE_URL` at a fresh database. Running `python data/make_sample.py` replaces both JSON files with the practice data. Startup leaves an existing database untouched. To try the new menus while keeping an older SQLite file, set `$env:DATABASE_URL = 'sqlite:///twiggy-practice-v2.db'` in PowerShell before starting the app. A new file starts with no accounts.

Each city has 20 venues with 25 dishes each. Full dish names are unique across the catalog. Some base recipes appear with different sides. The generator uses fictional ingredients, prices and opening status. Tests check that regeneration matches both files, names stay distinct and all dishes have a valid restaurant and consistent labels.

Sign up in Hyderabad with a ₹300 budget. Try “I’m hungry”, “Something spicy under ₹300”, “Make it two”, then “Yes”. Over-budget orders require another yes. Try “My usual” after ordering. The Speak button appears in compatible browsers on localhost or HTTPS.

Use **−** and **+** to edit portions. Reducing a quantity to zero removes the dish. Select **Review cart** to see the new total before confirming. Refreshing the page restores recent messages and follows your latest chat order. Say “cancel my order” while it is still placed or accepted to cancel it.

### Configuration

Leave `LLM_API_KEY` blank for offline mode. Setting it enables model requests to `LLM_BASE_URL` with `LLM_MODEL`. This sends profile, chat and tool data to the provider and can incur charges. Prices in the example environment are configurable estimates per million tokens. Keep all secrets in the ignored `.env`.

The food subtotal excludes fees and tax. Totals above ₹2,000 or the profile budget require another confirmation. Travel time uses three minutes per kilometre from the city's average restaurant position. The cart allows one restaurant and up to 20 portions per dish. Dishes with unknown allergen data are excluded for users with allergies.

## Connect an MCP client

With the app running, create a fresh evaluation account in PowerShell. The token lasts one day.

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

## Verification

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m evals.offline
```

Both commands start their own local service with temporary SQLite storage and the offline planner. Pytest includes all 54 practice intents. The second command runs just those cases and writes [a row for each case](evals/results.md). A failed case produces a nonzero exit code.

To test an already running practice service, use `python -m evals.run` with `PUBLIC_URL` set to its address. This creates accounts and simulated orders there. Use matching catalog files and check the model settings first. `EVAL_PAUSE` sets a delay in seconds between requests.

The local run on 23 December 2026 passed **106 tests**, including the chat cases below. Each case uses a fresh account, real HTTP and MCP calls and a separate checker against raw menu data. The official dataset, challenge intents and companion ZIP were unavailable.

**Practice intents passed — 54/54**

Model — offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

No failed cases.

The first standalone 54-case run passed 52 cases. Two newly issued tokens received HTTP 401 on the next request. Database transactions now finish before the response goes out. The rerun passed all 54 cases, and a regression test checks immediate profile access for 15 successive accounts on the same connection.

The first 42-case run scored 41/42. “Two dosas under ₹150 total” produced a ₹182 order because the planner used ₹150 per portion. Dividing the available total by the requested quantity before search fixed that case. A paired case still allows two dosas under ₹200.

The official Python MCP client exercised all eight tools. Chrome checks covered desktop, phone width, simulated speech and delivery. Live Gemini, Claude Desktop, Cursor and physical microphone input were outside this local verification.

## Deployment configuration

`render.yaml` provides the build, start and health check settings. For a future deployment, supply the Neon PostgreSQL connection string as `DATABASE_URL` and the exact HTTPS origin as `PUBLIC_URL`. Render generates a separate signing secret. Start with one worker and use `/healthz` to check availability. The service runs offline by default. No public deployment was created.

See [architecture and limits](ARCHITECTURE.md) for the security boundaries, chat decisions and transaction flow.
