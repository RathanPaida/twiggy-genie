# Twiggy Genie • A beginner’s implementation guide

Use this guide with the 24 December 2026 Future Features Roadmap. Its numbers match the PDF. The starting revision is `765fae2`. Use a separate checkout if you want to practise building each step yourself. On the completed branch, run the checks and read the named files instead of adding the same code twice.

**Local check on 24 December 2026** · 145 automated tests passed, including 60 practice conversations. Browser checks passed at 1280 and 375 pixels with mocked speech. The separate organizer run met 35 of 40 sample expectations. Hosted services, live model usage and physical devices are release checks for later.

## Start here

Twiggy is a simulator. An HTTP route accepts a request, a Python function checks it, and a transaction saves all changes together. SQLite stores the local tables in one file. MCP lets a client call named tools over HTTP. Server-sent events (SSE) are small messages sent over one open response. JWTs are signed session tokens. Never paste keys or tokens into a screenshot, issue or commit.

1. Install Python 3.13 and Git. In VS Code open the folder containing `requirements.txt`. Open Terminal → New Terminal. The commands below use PowerShell.
2. If you already have `.venv` and `.env`, keep them. On a fresh checkout run the following. The secret command refuses to overwrite an existing file.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write(pathlib.Path('.env.example').read_text().replace('JWT_SECRET=', 'JWT_SECRET='+secrets.token_hex(32)))"
```

3. Use a disposable database for learning. Stop any old server with Ctrl+C. Back up existing data before a migration. The environment variables below affect only this terminal.

```powershell
$py = ".venv\Scripts\python.exe"
$env:DATABASE_URL = "sqlite:///learning.db"
$env:PUBLIC_URL = "http://127.0.0.1:8000"
& $py -m app.seed --verify
& $py -m alembic upgrade head
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

4. Visit http://127.0.0.1:8000/ and create a test account. Visit /docs for the interactive API. On the same origin the browser sends the sign-in cookie automatically. In a second terminal run `.venv\Scripts\python -m pytest -q`. The suite creates its own temporary service. It does not require a running server. The baseline had 106 tests including 54 chat cases.
5. Trace “one dosa” from the browser's `send` through `app/main.py`, `agent.run_turn`, `app/mcp_server.py`, `commerce.search` and `guards.dish_problem`. A preview is a quote. A later clear yes allows placement through `gate.py`. Keep the gate independent of the language model.

### Choose the catalog before you begin

This workspace contains `1797832421911-twiggy_genie_v1.zip`. The ordinary server uses the clean practice data. To run the organizer version instead, stop the server and use the following in a terminal at the project root. No extraction is required. The ZIP stays outside Git.

```powershell
$py = ".venv\Scripts\python.exe"
$zip = (Get-Item .\1797832421911-twiggy_genie_v1.zip).FullName
& $py -m app.seed --verify --source $zip
& $py -m evals.offline --catalog $zip
.\run-organizer.ps1 -Catalog $zip
```

The last command runs the app with a separate `twiggy-organizer.db`. If your shell disallows local scripts, set `$env:TWIGGY_CATALOG = $zip`, `$env:DATABASE_URL = "sqlite:///twiggy-organizer.db"` and `$env:PUBLIC_URL = "http://127.0.0.1:8000"` in a new terminal and run `& .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1`. Close that terminal to discard its settings.

A successful audit prints 120 restaurants and 3,000 dishes. The supplied ZIP has 8 descriptions that require filtering. Each of its 40 sample requests runs through the local service. A nonzero evaluator exit means at least one expectation was unmet. See [the organizer report](evals/organizer-results.md) and [practice results](evals/results.md). Cases 5, 15 and 29 request biryani where no open venue offers it. Cases 20 and 34 request a dessert below ₹150 with dietary constraints. These five cases should not be turned into orders for unrelated food.

| Source field | Mapping | Why it matters |
|---|---|---|
| R001, D0001 | Keep string IDs unchanged | Automated clients use them directly |
| lng | Restaurant.lon | Calculate distance in km |
| veg_type, jain_friendly | Dish.food_type, Dish.jain | Keep egg, Jain and vegetarian rules separate |
| spice_level, prep_minutes | Dish.spice, Dish.prep_minutes | Use per-dish preparation time for ETA |
| venue cuisine | Dish.cuisine if absent | Search by cuisine |
| unknown allergen data | None | Exclude for users with allergies |

### Find the right code

| For this change | Start here | Then check |
|---|---|---|
| Browser layout or a click | [HTML](app/static/index.html) and [JavaScript](app/static/shop.js) | [Playwright](evals/browser.py) |
| New REST endpoint | [Routes](app/main.py) and [auth](app/auth.py) | [HTTP tests](tests/test_http.py) |
| Cart rule or tool | [Commerce](app/commerce.py) and [MCP tools](app/mcp_server.py) | [Commerce tests](tests/test_commerce.py) |
| Assistant reply | [Offline parser](app/demo.py), [model](app/agent.py), [gate](app/gate.py) | [Intent runner](evals/run.py) |
| Database field | [Models](app/db.py) and [migrations](alembic/versions) | Run Alembic check |
| Guard, rate limit or lock | [Guards](app/guards.py) and [controls](app/controls.py) | [Roadmap tests](tests/test_roadmap.py) |

## Build order and safety rules

Work down the four phases. Add the migration machinery from #16 before changing the first table. Add a failing test for each new behavior, make the smallest working change and repeat the test. Keep all cart rules in commerce so REST, chat and external tools get the same answer. In SQLAlchemy, `flush()` sends changes inside the transaction. Exiting a successful transaction commits it. Raising an error must undo incomplete work.

| Phase | Implement | Exit check |
|---|---|---|
| 1 | #1, #3, #4 | Clock boundaries, Hindi orders, schema audit and measured offline run |
| 2 | #5 through #8 | Change preferences, browse, buy, track and reorder with fees |
| 3 | #2, #9 through #12 | Two accounts, one shared cart, safe edits, streaming |
| 4 | #13 through #16 | Guard tests, session rotation, audit, migration and CI |

## Phase 1 • Make the assistant usable across cities

### 1. Time-aware suggestions

In `app/demo.py` write a function that accepts a time for testing and defaults to `datetime.now(ZoneInfo("Asia/Kolkata"))`. Convert hour and minute to minutes since midnight. Test the lower bound inclusively and the upper bound exclusively. Add `tzdata` for Windows. In `app/agent.py` add the local time and slot to the model context on every request. Use the same function in offline mode.

| IST | Slot | Suggestions |
|---|---|---|
| 06:00 to 11:00 | breakfast | poha, idli, dosa |
| 11:00 to 15:30 | lunch | thali, biryani |
| 15:30 to 19:00 | snacks | chaat, momos |
| 19:00 to 23:30 | dinner | soup, curry |
| remaining hours | late_night | light soup or idli |

**Check** “I’m hungry” asks one question and leaves the cart empty. Supply 10:59 and 11:00 in tests and compare the choices. Explicit food requests always take priority.

### 3. Voice and regional requests

1. Add English (India) and Hindi (India) to the chat form in `app/static/index.html`. Set recognition and speech synthesis language on every use. Pass the selected locale in POST /api/chat. Keep typing available on browsers without recognition.
2. Convert Hindi aliases and quantities to catalog search words before parsing. Preserve the original message for display. Use localized replies for clarification, no matches, review and confirmation. Menu names stay as stored. Never substitute another product for a missing one.
3. In `evals/intents.json` give each case an ID, city, diet, allergy list, budget, ordered list of messages, outcome and independent checks. Try “दो इडली” and “ek dosa” in different cities. Verify the receipt quantity. Include chai, gulab jamun, chawal and subzi. Missing items must leave no order.
4. For hardware verification open HTTPS on a real phone, allow microphone access, switch languages and speak a request. Check the spoken total and confirm only after review. Browser mocks cannot certify microphone or voice quality.

### 4. Data, live provider and deployment

Run `python -m app.seed --verify` using the virtual environment. Inspect organizer files in a separate directory first. Validate unique IDs, restaurant links, price, diet, spice, coordinates and malicious descriptions. Unknown allergens must stay unknown. Adapt `restaurant_from` and `dish_from` to actual fields before switching inputs. Use a fresh DB, preserve the practice files and verify the counts against the organizer's description. Keep the evaluator on the same files as the service.

Start with `python -m evals.offline`. For a live benchmark use a private practice database, put the authorized provider key and model in the server environment, set `EVAL_PAUSE` and configured token prices, restart and run `python -m evals.run` against that server. Save a copy of the prior report before running. Record model name, failures, elapsed time, token counts and estimated cost. A live run shares chat and tool content with the provider and may incur charges. See the release checklist below for hosting.

## Phase 2 • Build the storefront

### 5. Preferences and delivery location

Add optional `address_label`, `lat` and `lon` to User and Profile. Accept both coordinates or neither. Reject values outside ±90 and ±180 respectively. Add neighborhood choices for each city and clear obsolete coordinates when changing city. The form and panels live in index.html. All browser events are in shop.js. A preferences form calls PUT /api/profile and then reloads GET /api/cart. Recompute eligibility and warnings. Block unsafe checkout even if an item was added before an allergy change.

Use the restaurant and saved coordinates in the Haversine distance formula. If coordinates are missing, keep the city average. ETA is preparation minutes plus rounded 3 minutes per km. Test that the venue's own coordinates yield just preparation time. Do not send the address to a model.

### 6. Explore restaurants and add from chat

Call GET /api/restaurants with a query, price limit, minimum spice, open flag and sort. Display name, open state and ETA. Reuse the renderer for chat tool results and GET /api/restaurants/{id}/menu. Each dish needs a price, spice out of five, diet, Jain label when applicable and allergen chips. Use textContent for menu text. Filter for Jain, price below ₹150, heat 4+ and closed venues. Disable Add when closed. POST /api/cart with `{"dish_id":"1","quantity":1}` and render the response. The server always checks eligibility again.

### 7. Orders, tracking and reorder

Return only the signed-in user's snapshots from GET /api/orders and `list_orders`. Compute current stage from creation time. Use the order ID from a receipt to open /api/orders/{id}/live. Render five steps from PLACED through DELIVERED. Close the stream at delivery or cancellation. Enable Cancel only during PLACED and ACCEPTED. POST /api/orders/{id}/cancel must enforce ownership and stage even if the UI is bypassed.

Reorder into an empty cart through the normal add function. Load current prices and revalidate each item. If one fails, roll back the whole replay. Never reuse the old confirmation. **Check** Order, add a conflicting allergy, then try reorder. Expect a refusal with an empty cart.

### 8. Fees, GST and promo codes

Store codes, minimum subtotal, expiry and percentage or flat value in PromoCode. Apply and remove codes through POST /api/cart/promo and `apply_promo`. Use whole rupees. Show subtotal, delivery, simulated 5% GST, discount and payable total in the cart and preview. Calculate GST on the item subtotal, round half up and cap the discount at the subtotal. Only nonempty carts incur delivery. Charge ₹9 up to 3 km, ₹19 above 3 and up to 6 km, then ₹29. SAVE10 takes 10% off at ₹150, rounding the discount down. FLAT30 removes ₹30 at ₹300. An empty code removes the offer. Check budgets and high value against the **payable total**. Hash the complete quote and reprice before placement. Validate promo expiry again at checkout.

Example for a nearby restaurant with ₹9 delivery and no coupon: two ₹90 dosas cost ₹180 + ₹9 GST + ₹9 delivery = ₹198. An “under ₹200 total” request can pass. “Under ₹150 total” must fail. Update receipt checks independently in `evals/run.py`. Never change a failing expected price without explaining the calculation.

## Phase 3 • Share meals and improve chat

### 2. Group carts

Use the host's user ID as the existing cart key. Add a unique six-character invitation code, host, membership rows and item author. Keep separate rows for two people adding the same dish. Pick shared safety for the whole cart. Everyone must be in the same city. Check every member’s diet and combine allergens. Use member IDs in refusals, never email addresses. Lock the host row while editing shared contents.

1. Host calls POST /api/cart/group with `{}` or `create_group_cart`. Another signed-in user calls it with `{"code":"ABC123"}` using the returned code, or `join_group_cart`.
2. Reject a join if the person already has items or an existing dish would become unsafe. Display each contributor's item subtotal. Keep fees separate from these shares. Recheck everyone before preview and placement. Only the host checks out.
3. Test with two browser contexts. A vegetarian host avoiding peanuts and a Jain guest must both be able to eat every dish. Plain dosa should work. Masala dosa should fail. A guest can use DELETE /api/cart/group to leave with their own items removed. After placement nobody can reuse the code.

### 9. Combos and sorting

Parse quantities per phrase. Split “2 butter naan and paneer tikka” into two requirements. Search all eligible venues for both, intersect restaurant IDs and choose one matching venue before writing anything. Use one transaction so errors leave the old cart intact. Add `sort_by` to search with eta, price and spice. Sort dishes as well as venues. Compare “cheapest biryani” with the minimum valid catalog price.

### 10. Useful refusals

Count closed matches, diet exclusions and allergen exclusions separately and return the lowest available price when relevant. Return a few alternatives from a fresh filtered search. Do not add an alternative automatically. Try samosa at a closed restaurant and paneer with a dairy restriction. Verify the explanation and check every suggestion against the profile.

### 11. Clearing, switching and cooking notes

Expose DELETE /api/cart and `clear_cart`. On a restaurant conflict, explain the conflict and wait for explicit consent before clearing. Never treat consent to switch as permission to order. Keep temporary allergies until the cart ends. Validate notes at 120 characters, sanitize before storing, show them in review and copy them into receipts. Test a normal note and a hostile instruction. Changing a note must invalidate the quote.

### 12. Model streaming and fallback

Open the provider stream with `stream=True`. Parse data frames, combine fragmented tool arguments by index and yield text as `delta` events. Append to one message in the browser. A final message completes the same bubble. Retry HTTP 429 with bounded exponential backoff before any output. On timeout preserve the cart and show a retry message. Never automatically replay a completed tool. Test with a fake provider and a real offline order.

## Phase 4 • Production controls

### 13. Menu guardrails

Normalize Unicode, remove invisible formatting and fold lookalike letters before scanning text. Handle coconut milk, oat milk and peanut-free as specific phrases. Almond milk still indicates a tree nut. Explicit allergen metadata overrides descriptive claims. Include makhani, malai, khoya, rabri, rava, suji and jhinga. Test both positive and negative examples. This simulator cannot guarantee real ingredient safety.

### 14. Multiple workers and order streams

Use a per-user Redis lock when REDIS_URL is configured. Acquire with a unique owner and a 60-second expiry. Renew while the turn runs and release only your own lock. Use one worker without Redis. Derive the next order stage boundary from elapsed time and sleep until that boundary instead of querying every second. Close database sessions before sleeping. Verify concurrent turns in separate processes before scaling a hosted service.

### 15. Authentication and abuse controls

Rate-limit login and signup by IP and chat by account with a sliding window. Return HTTP 429 and a retry time. Disable evaluation tokens in production unless explicitly enabled with an admin key. Send the key in a header only from the benchmark client. Issue short-lived access and longer refresh tokens with unique IDs. Rotate on refresh, revoke on logout and check validity on REST and MCP. Confirm a second refresh with the previous token fails. Keep browser tokens in HttpOnly cookies.

### 16. Versioned schema, audit and CI

Use Alembic revisions for new tables and columns. Run `python -m alembic current` and `python -m alembic upgrade head` on a copy of an old DB and on a blank DB. Compare user, order and cart counts. Do not stamp an unverified database or delete a database to solve a migration error. New schema changes need their own reviewed revision.

Write AuditEvent rows for previews, placements and refusals. Record time, source, action, user ID and minimal safe details. Keep failures even after rollback. Never record bearer tokens, notes or raw conversation text. GitHub Actions should install dependencies, run pytest, generate the isolated report and run Playwright. Test locally before publishing.

## Practical walkthroughs

### Use the API without writing a frontend

Open the running practice service. Copy this into a second PowerShell terminal. It creates a temporary-style evaluation account on that service, so use a practice database. Do not share the token. The example ends at preview.

```powershell
$base = "http://127.0.0.1:8000/api"
$session = Invoke-RestMethod "$base/eval/token" -Method Post -ContentType application/json -Body '{"city":"Hyderabad","diet":"veg"}'
$headers = @{Authorization = "Bearer " + $session.token}
Invoke-RestMethod "$base/cart" -Headers $headers -Method Post -ContentType application/json -Body '{"dish_id":"1","quantity":2,"note":"Light roast"}'
Invoke-RestMethod "$base/cart/promo" -Headers $headers -Method Post -ContentType application/json -Body '{"code":"SAVE10"}'
$review = Invoke-RestMethod "$base/orders/preview" -Headers $headers -Method Post
$review | Select-Object item_total, delivery_fee, gst, discount, total, warnings
```

Expect 180, 9, 9, 18 and 180 respectively. Inspect the items and warnings first. Use the browser chat for the consent demonstration since this evaluation account is separate. The ordinary sample user can type “2 butter naan and paneer tikka under 400”. Expect two items, ₹360 in food and ₹387 due. Type “yes” only if ready. Change the profile budget to ₹200 and repeat to see the second consent request.

### Test one feature at a time

```powershell
$py = ".venv\Scripts\python.exe"
& $py -m pytest tests/test_roadmap.py -q -k group
& $py -m pytest tests/test_roadmap.py -q -k "clock or localization"
& $py -m pytest tests/test_roadmap.py -q -k "stream or timeout or redis"
& $py -m pytest tests/test_http.py -q -k concurrent
& $py -m playwright install chromium
& $py -m evals.browser
```

For installed Google Chrome set `$env:BROWSER_CHANNEL = "chrome"` before the browser command. The script launches headless windows and simulates speech. It checks desktop and 375-pixel widths. A test failure shows the file and line after the traceback. Read the final assertion first and reproduce it with `-k` before rerunning everything.

### Run an authorized live evaluation later

1. Create a dedicated working directory or fresh database. Keep real users out. In the server's private environment set the approved LLM_API_KEY, LLM_BASE_URL, LLM_MODEL and the correct per-million-token LLM_PRICE_IN and LLM_PRICE_OUT. Leave the key blank for offline work.
2. Use the same catalog and exact PUBLIC_URL in both terminals. Set TWIGGY_CATALOG to the organizer ZIP for the organizer run. Start the server. If using the production gate, enable EVAL_ENABLED=1 and configure the same private EVAL_ADMIN_KEY in both terminals. The runner sends it only to /api/eval/token using X-Eval-Admin-Key.
3. Copy the offline report before benchmarking. Set `$env:EVAL_PAUSE = "2"` and run `.venv\Scripts\python -m evals.run`. Read the model, per-case seconds, token figures, estimated spend and failures. The offline command deliberately clears the model key and cannot be used to measure live performance.
4. After the test disable evaluation access and return to offline configuration. Keep the provider report separate. Record any missing provider usage rather than claiming a free run.

### Deploy later and test the public URL

1. Use an authorized Neon project and a new database. Copy its PostgreSQL connection string with TLS into the hosting dashboard’s DATABASE_URL secret. Never put it in a workflow or committed file.
2. In Render connect the repository with the completed local changes, select the blueprint in render.yaml, set PUBLIC_URL to the exact HTTPS origin without a path and let Render generate JWT_SECRET. Leave APP_ENV=production and EVAL_ENABLED=0 outside a controlled test. The deployment defaults to practice files. A hosted organizer run requires the organizer ZIP to be mounted privately and TWIGGY_CATALOG set to its location.
3. Start with one worker. The start command applies Alembic before serving. For more workers configure a shared REDIS_URL, then verify two concurrent turns for one account serialize and two unrelated accounts can progress. The local Redis tests use an emulator.
4. Open /healthz and check for `{"ok":true}`. To enable the optional ten-minute check, set the GitHub Actions repository variable TWIGGY_HEALTH_ORIGIN to the HTTPS origin. Without it the job skips. Check that scheduled requests are allowed on the hosting plan.
5. Use the MCP examples in [README](README.md). List 14 tools, inspect a menu, preview and confirm. Try an invalid confirmation and a different account. Disconnect test clients and revoke access after verification.

## Release checklist

- [ ] Run `python -m pytest -q` and `python -m evals.offline`. Read every failed case in `evals/results.md`. Run the browser smoke test described in the README.
- [ ] Confirm fake, expired, reused and foreign previews fail. Try over ₹2,000 and a smaller budget. The first yes must request another confirmation. Check cancellation after the allowed window.
- [ ] Verify official files separately and benchmark the approved model. Keep local simulation, live model and official scores separate.
- [ ] Create an authorized Neon database and use its private PostgreSQL connection string with TLS in Render's secret settings. Connect the target repository, use `render.yaml`, set PUBLIC_URL to the exact HTTPS origin and run migrations before serving. Start with one worker. Set the evaluation gate deliberately. Keep secrets out of Git.
- [ ] Check /healthz, the gated token endpoint and /mcp over HTTPS. Configure the optional 10-minute health workflow only for a host where scheduled checks are allowed. Verify tool listing and a preview in Inspector, Cursor and Claude Desktop using the README. Confirm tokens never appear in shared screenshots.
- [ ] Test physical microphone and tracking on mobile Chrome and Safari. Demonstrate the confirmation gate, an evaluation fix and one bonus feature. Check `git status --short` for secrets and local files.

## When something goes wrong

| Symptom | First check |
|---|---|
| Python cannot import a package | Use the virtual environment's interpreter and reinstall requirements there. |
| Server starts but data is old | Check DATABASE_URL. Seeding leaves populated tables intact. |
| HTTP 401 or 403 | Sign in again or check the evaluation gate and admin header. |
| Cart changed or a promo expired | Review prices, remove the invalid code and request a fresh preview. |
| Browser shows no microphone | Try localhost or HTTPS, check permissions and type if recognition is unavailable. |
| Chat cannot reach MCP | PUBLIC_URL must reach this exact service and port. Restart after changing environment variables. |
| Alembic reports a conflict | Stop the server, inspect the current revision and test the change on a copy. Restore the backup if necessary. |
