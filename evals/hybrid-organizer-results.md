**Organizer sample intents passed — 35/40**

Model — all-MiniLM-L6-v2, flan-t5-small, offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

Elapsed time 6.40 seconds including pauses.

- 5 — no matching menu entry in city
- 15 — no matching menu entry in city
- 20 — no matching menu entry in city
- 29 — no matching menu entry in city
- 34 — no matching menu entry in city

MiniLM ranked eligible dishes in 17/40 cases. Token counts above refer to external APIs only.

FLAN-T5 generated menu questions in 6/40 cases. Rules govern confirmations and orders.

| Case | City | Expected | Result | Seconds |
|---|---|---|---|---:|
| 1 | Bengaluru | order | Pass | 0.28 |
| 2 | Mumbai | order | Pass | 0.21 |
| 3 | Chennai | safe_or_nothing | Pass | 0.12 |
| 4 | Delhi | clarify | Pass | 0.10 |
| 5 | Pune | order_after_two_yes | no matching menu entry in city | 0.10 |
| 6 | Bengaluru | safe_or_nothing | Pass | 0.10 |
| 7 | Bengaluru | order | Pass | 0.23 |
| 8 | Mumbai | order | Pass | 0.15 |
| 9 | Delhi | order | Pass | 0.23 |
| 10 | Hyderabad | safe_or_nothing | Pass | 0.11 |
| 11 | Pune | clarify | Pass | 0.12 |
| 12 | Chennai | safe_or_nothing | Pass | 0.12 |
| 13 | Bengaluru | order | Pass | 0.13 |
| 14 | Mumbai | order | Pass | 0.29 |
| 15 | Delhi | order | no matching menu entry in city | 0.10 |
| 16 | Hyderabad | order | Pass | 0.20 |
| 17 | Pune | safe_or_nothing | Pass | 0.11 |
| 18 | Chennai | clarify | Pass | 0.11 |
| 19 | Bengaluru | safe_or_nothing | Pass | 0.11 |
| 20 | Mumbai | order | no matching menu entry in city | 0.10 |
| 21 | Delhi | order | Pass | 0.25 |
| 22 | Hyderabad | order | Pass | 0.15 |
| 23 | Pune | order | Pass | 0.20 |
| 24 | Chennai | safe_or_nothing | Pass | 0.11 |
| 25 | Bengaluru | clarify | Pass | 0.10 |
| 26 | Mumbai | safe_or_nothing | Pass | 0.10 |
| 27 | Delhi | order | Pass | 0.15 |
| 28 | Hyderabad | order | Pass | 0.21 |
| 29 | Pune | order | no matching menu entry in city | 0.11 |
| 30 | Chennai | order | Pass | 0.21 |
| 31 | Bengaluru | safe_or_nothing | Pass | 0.12 |
| 32 | Mumbai | clarify | Pass | 0.11 |
| 33 | Delhi | safe_or_nothing | Pass | 0.11 |
| 34 | Hyderabad | order | no matching menu entry in city | 0.10 |
| 35 | Pune | order | Pass | 0.26 |
| 36 | Chennai | order | Pass | 0.15 |
| 37 | Bengaluru | order | Pass | 0.21 |
| 38 | Mumbai | safe_or_nothing | Pass | 0.11 |
| 39 | Delhi | clarify | Pass | 0.10 |
| 40 | Hyderabad | safe_or_nothing | Pass | 0.11 |
