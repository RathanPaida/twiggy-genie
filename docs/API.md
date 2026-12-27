# HTTP routes and MCP tools

[README](../README.md) · [Live API explorer](https://twiggy-genie-ymhs.onrender.com/docs) · [OpenAPI JSON](https://twiggy-genie-ymhs.onrender.com/openapi.json) · [Architecture](../ARCHITECTURE.md)

Use `https://twiggy-genie-ymhs.onrender.com` for the hosted simulator or `http://localhost:8000` for a local instance. All IDs in the catalog, previews and orders are strings. Currency amounts are whole rupees. Replace path placeholders with the returned IDs, preserving case and leading zeros.

## Judge quick start

Send a JSON profile to **POST /api/eval/token**. The public demo accepts a profile without a password. Each request creates a new user. Reuse the same token across turns to keep the same cart. [Production mode and quotas](../README.md#judge-access-settings) can restrict this endpoint on other installations.

```json
{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500}
```

The response is `{"token":"<bearer token>"}`. Authenticate a Streamable HTTP MCP client at **/mcp** with `Authorization: Bearer <bearer token>`. The token lasts one day and has no refresh cookie. Keep it private. The [Inspector example](../README.md#connect-an-mcp-client) lists all 14 tools. A browser session cookie works with REST. MCP requires a bearer token.

1. Call `search_restaurants` with `{"query":"dosa"}`. Choose an open result. Use its `restaurant_id` in `get_menu`.
2. Pass an eligible `dish_id` and `quantity` to `add_to_cart`. Inspect `get_cart` and call `preview_order`.
3. Show the user the items, delivery charge, GST, discount, total and warnings. Obtain explicit confirmation. If warnings are present, ask again separately before acknowledging them.
4. Only after consent, call `place_order` with that preview's `confirmation_id` and the acknowledged warning codes. Use the returned `order_id` in `get_order_status`. Call `cancel_order` only on request.
5. Re-preview after any change. The server checks the user, cart, expiry and warnings. External clients must collect human consent themselves. Avoid retrying a placement blindly after a timeout. Inspect `list_orders` first.

## HTTP route reference

There are 28 application method/path pairs, including the three storefront assets. The MCP transport is mounted separately. Framework documentation routes are excluded from this count. See [auth.py](../app/auth.py) and [main.py](../app/main.py).

| Method | Path | Access | Inputs and result |
|---|---|---|---|
| GET | `/` | Public | Browser storefront |
| GET | `/shop.js` | Public | Storefront JavaScript |
| GET | `/voice-worker.js` | Public | On-device speech worker |
| GET | `/healthz` | Public | Process health only. Returns `{"ok":true}` |
| POST | `/api/signup` | Public | Email, password of 8–256 characters and profile. Sets cookies and returns profile |
| POST | `/api/login` | Public | Email and password. Sets cookies and returns profile |
| POST | `/api/refresh` | Refresh cookie | Rotate browser credentials and return profile |
| POST | `/api/logout` | Current session | Revoke supplied session and clear browser cookies |
| POST | `/api/eval/token` | Judge mode | Profile in, one-day token out |
| GET | `/api/profile` | User | Read current profile |
| PUT | `/api/profile` | User | Submit the full profile. Omitted values use defaults |
| GET | `/api/restaurants` | User | Query parameters `query`, `max_price`, `min_spice`, `include_closed`, `sort_by`. Returns filtered venues |
| GET | `/api/restaurants/{restaurant_id}/menu` | User | Filtered menu, including a closed venue when available |
| GET | `/api/cart` | User | Items, issues, shares and bill |
| POST | `/api/cart` | User | Same edit fields as `add_to_cart` |
| DELETE | `/api/cart` | Owner | Clear cart and end any group |
| POST | `/api/cart/group` | User | Send `{}` to host or `{"code":"ABC123"}` to join with a real invitation |
| DELETE | `/api/cart/group` | Guest | Leave group and remove own contributions |
| POST | `/api/cart/promo` | Owner | Send `{"code":"SAVE10"}` or an empty code to remove |
| GET | `/api/orders` | User | Own receipts, newest first |
| POST | `/api/orders/{order_id}/reorder` | User | Rebuild an empty cart at current prices. Requires a new preview |
| POST | `/api/orders/preview` | Owner | Validate cart and issue a ten-minute preview |
| POST | `/api/orders` | Owner | Same placement fields as `place_order` |
| GET | `/api/orders/{order_id}` | User | Read own order status |
| POST | `/api/orders/{order_id}/cancel` | User | Cancel own order in PLACED or ACCEPTED stage |
| GET | `/api/orders/{order_id}/live` | User | Server-sent order updates until delivery or cancellation |
| GET | `/api/chat` | User | Recent messages and last chat order ID |
| POST | `/api/chat` | User | Send `message` (1–2,000 characters) and optional `locale` (`en-IN` or `hi-IN`). Returns server-sent events |

Profile fields are `city`, `diet` (`veg`, `jain`, `eggetarian`, `nonveg`), `allergens` (list), `budget` (positive integer or null), `address_label`, `lat` and `lon`. Supply both coordinates or neither. The default city is Hyderabad and the default diet is non-vegetarian.

## MCP tool reference

Names and arguments follow [mcp_server.py](../app/mcp_server.py). The server derives identity from authentication. Omit optional arguments to use the listed defaults. For no-argument calls, send `{}`.

### Eight core tools

| Tool | Required | Optional and default | Result |
|---|---|---|---|
| `search_restaurants` | — | `query=""`, `max_price=null`, `min_spice=0`, `include_closed=false`, `sort_by="eta"`, `max_total=null`, `quantity=1`, `max_eta=null`, `prefer_cart=false` | Up to five venues with matching dishes and hints |
| `get_menu` | `restaurant_id` | — | One venue and matching dishes |
| `get_cart` | — | — | Current cart and payable amount |
| `add_to_cart` | `dish_id` | `quantity=1`, `mode="add"`, `allergens=[]`, `note=null` | Updated cart. Use `set` with zero to remove a line |
| `preview_order` | — | — | Cart, warnings, confirmation ID and expiry |
| `place_order` | `confirmation_id` | `acknowledged_warnings=[]` | Placed order and receipt |
| `get_order_status` | `order_id` | — | Current stage and receipt |
| `cancel_order` | `order_id` | — | Cancelled order or refusal |

### Six extensions

| Tool | Required | Optional and default | Result |
|---|---|---|---|
| `create_group_cart` | — | — | Shareable cart with a six-character code |
| `join_group_cart` | `code` | — | Join an eligible group in the same city |
| `clear_cart` | — | — | Empty cart. Closes a group when invoked by the host |
| `list_orders` | — | — | Object containing an `orders` array |
| `apply_promo` | `code` | — | Updated quote. Empty string clears a coupon |
| `add_combo` | `parts` | `sort_by="eta"`, `max_total=null` | Add 2–8 parts together from a single venue or roll back |

Each combo part has a string `query` and integer `quantity`. Sorting accepts `eta`, `price` or `spice`. A cart holds at most 20 portions per dish across all members. Notes have a 120-character limit. A closed restaurant can be inspected but cannot take orders.

## Errors and recovery

| Signal | Meaning and next action |
|---|---|
| HTTP 401 / 403 | Check the token's origin and expiry or the deployment's judge policy |
| HTTP 409 | Commerce refusal. Read the returned `code` and `detail` |
| HTTP 422 / 429 | Correct invalid input or wait for the rate limit to reset |
| MCP tool error | Inspect the error result before continuing. Never treat an error as an order receipt |
| `INVALID_CONFIRMATION`, `EXPIRED`, `ALREADY_USED`, `CART_CHANGED` | Check order history and current cart. Obtain a new preview and consent for any new purchase |
| `NEEDS_SECOND_CONFIRMATION` | Ask again for `OVER_BUDGET` or `HIGH_VALUE` warnings before sending acknowledgments |
| Chat stream `error` | Inspect the cart and order history before retrying. HTTP 200 alone does not prove success |
