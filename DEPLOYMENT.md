# Deploy Twiggy Genie for judging

The free configuration uses one Render web service and one PostgreSQL database on Render or Neon. The browser, API and MCP tools share the same origin. The model is offline until an eligible live service is configured. The public repository contains practice data. The organizer ZIP stays on your computer.

## Recover a Render Postgres deployment after migrations

If startup reports "Expected the preloaded organizer database", use this path for Render Postgres. Skip the Neon import below.

1. In Render, open the Postgres database used by the web service. Under Connect, copy the External Database URL privately.
2. In a local PowerShell terminal in this project run the command below. Paste the URL at its hidden prompt. The importer accepts existing Twiggy tables and refuses to replace a different or partial catalog.

```powershell
.venv\Scripts\python -m app.prepare_render
```

3. After the import reports 120 restaurants and 3,000 dishes, verify the web service DATABASE_URL points to the same database. Use its internal URL for a service in the same region and account. Keep REQUIRE_ORGANIZER=1.
4. In the web service choose Manual Deploy, then Deploy latest commit. Check /healthz for a successful response. If a different catalog is detected, stop and check the target database before making changes.

## 1. Connect the accounts

Connect Render and Neon in ChatGPT if available. Sign in on each provider's own page. Allow Render access to the RathanPaida/twiggy-genie repository. Use the free plans. Stop at any billing prompt. Do not share passwords, session cookies, one-time codes, personal access tokens or screenshots of secrets in chat.

If connecting the services directly is unavailable, the following steps work through their dashboards. You don't need a Render API key or a Neon management key.

## 2. Prepare the database before deploying

1. Open the [Neon console](https://console.neon.tech/). Create a new free project for Twiggy and choose an empty database. Use a region near your web service.
2. Click **Connect**. Select that database and turn pooling off. Copy the direct PostgreSQL connection string with TLS. Treat it like a password.
3. On this computer open the project root in PowerShell. Keep the original ZIP in that folder. Run the next command once. Paste the connection string at the hidden prompt and press Enter. It will not echo.

```powershell
.venv\Scripts\python -m app.prepare_neon
```

For assisted setup instead, put only the direct connection string on one line in the Git-ignored local file `.local/neon-url.txt`, save it and tell me “Neon is ready in the local file. Import the organizer data.” Do not send the file. Never use this method in a shared or synced folder. Clear the file once the import and hosting configuration are complete.

The importer validates the ZIP before writing, refuses a database with existing tables, applies migrations and loads the organizer records. It does not upload local accounts or orders. Expected output includes 120 restaurants and 3,000 dishes. If a previous import failed, inspect the database before trying again.

## 3. Create the web service

1. Open [Render](https://dashboard.render.com/) and choose **New → Blueprint**. Connect the GitHub repository and select main. Render reads the root render.yaml.
2. Confirm a single free web service. Set DATABASE_URL privately to the same connection string in the provider dashboard. Keep APP_ENV=production and REQUIRE_ORGANIZER=1. Render generates JWT_SECRET. The app reads RENDER_EXTERNAL_URL automatically. Only set PUBLIC_URL when a different exact HTTPS origin is required.
3. Deploy and read the service logs. If the catalog check fails, verify the target database and step 2. Do not switch to the practice data for grading.
4. Open the assigned HTTPS address and its /healthz path. Expect a JSON object with ok set to true. Send only the public URL and any redacted error summary in chat.

## 4. Verify grading and model access

- The contest service accepts a profile at POST /api/eval/token. JUDGE_MODE=public enables this path independently of the private EVAL_ENABLED switch. The Blueprint selects public mode and the original manually deployed contest hostname uses it with the production organizer catalog. Any visitor can get a new ordinary simulated account. Each bearer token lasts one day, receives no refresh cookie and supports revocation via logout. Limits are 60 per client address per minute, 120 per instance per minute and 500 per instance per hour. The default in-memory counters reset on restart. Synthetic rows persist.
- Set JUDGE_MODE=off to stop new evaluation tokens. Existing tokens expire or can be revoked by logout. Set JUDGE_MODE=standard, EVAL_ENABLED=1 and a private EVAL_ADMIN_KEY for header-only grading in production. A configured admin key prevents anonymous issuance. Public grading is disabled when an external LLM key is configured. Keep new private deployments in standard mode.
- Use LOCAL_GENERATION=1 and SEMANTIC_SEARCH=1 for the self-hosted models. Initial startup downloads pinned model files and checks hashes. If downloads fail, the rules planner stays online. Run the judge smoke test after deployment to verify generation. Set LOCAL_GENERATION=0 to turn off FLAN-T5.
- Keep one worker. No Redis account is necessary for this configuration. Free hosting can sleep after 15 minutes. Verify cold starts before grading.
- The reported self-hosted benchmark uses actual constrained generation and embeddings. Confirm any separate provider-specific grading requirement with the organizers.
- From a separate device test sign-up, search, group membership, checkout, cancellation and tracking. Verify the eight required tools out of 14 using an authenticated MCP client at /mcp. Ensure a fresh preview and a second confirmation above the threshold.
- Run the model-backed organizer evaluation with the same ZIP and public origin following IMPLEMENTATION_PLAN.md. Keep the local baseline separate. Publish the actual model results for at least 25 samples, one failure and fix, the live URL and a bonus demonstration in the README. Confirm the deadline and exact submission fields in your participant dashboard.

Provider references include [Neon connections](https://neon.com/docs/connect/connect-from-any-app), [Render Blueprints](https://render.com/docs/infrastructure-as-code), [Render environment variables](https://render.com/docs/environment-variables) and [free service limits](https://render.com/docs/free).
