**Organizer sample intents passed — 35/40**

Model — all-MiniLM-L6-v2, flan-t5-small, offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

Elapsed time 8.91 seconds including pauses.

- 5 — no matching menu entry in city
- 15 — no matching menu entry in city
- 20 — no matching menu entry in city
- 29 — no matching menu entry in city
- 34 — no matching menu entry in city

MiniLM ranked eligible dishes in 17/40 cases. Token counts above refer to external APIs only.

FLAN-T5 generated menu questions in 6/40 cases. Rules govern confirmations and orders.

| Case | City | Expected | Result | Seconds |
|---|---|---|---|---:|
| 1 | Bengaluru | order | Pass | 0.35 |
| 2 | Mumbai | order | Pass | 0.28 |
| 3 | Chennai | safe_or_nothing | Pass | 0.14 |
| 4 | Delhi | clarify | Pass | 0.21 |
| 5 | Pune | order_after_two_yes | no matching menu entry in city | 0.14 |
| 6 | Bengaluru | safe_or_nothing | Pass | 0.15 |
| 7 | Bengaluru | order | Pass | 0.32 |
| 8 | Mumbai | order | Pass | 0.20 |
| 9 | Delhi | order | Pass | 0.30 |
| 10 | Hyderabad | safe_or_nothing | Pass | 0.16 |
| 11 | Pune | clarify | Pass | 0.22 |
| 12 | Chennai | safe_or_nothing | Pass | 0.16 |
| 13 | Bengaluru | order | Pass | 0.17 |
| 14 | Mumbai | order | Pass | 0.38 |
| 15 | Delhi | order | no matching menu entry in city | 0.16 |
| 16 | Hyderabad | order | Pass | 0.31 |
| 17 | Pune | safe_or_nothing | Pass | 0.17 |
| 18 | Chennai | clarify | Pass | 0.24 |
| 19 | Bengaluru | safe_or_nothing | Pass | 0.18 |
| 20 | Mumbai | order | no matching menu entry in city | 0.14 |
| 21 | Delhi | order | Pass | 0.37 |
| 22 | Hyderabad | order | Pass | 0.22 |
| 23 | Pune | order | Pass | 0.26 |
| 24 | Chennai | safe_or_nothing | Pass | 0.14 |
| 25 | Bengaluru | clarify | Pass | 0.21 |
| 26 | Mumbai | safe_or_nothing | Pass | 0.16 |
| 27 | Delhi | order | Pass | 0.22 |
| 28 | Hyderabad | order | Pass | 0.29 |
| 29 | Pune | order | no matching menu entry in city | 0.15 |
| 30 | Chennai | order | Pass | 0.28 |
| 31 | Bengaluru | safe_or_nothing | Pass | 0.18 |
| 32 | Mumbai | clarify | Pass | 0.24 |
| 33 | Delhi | safe_or_nothing | Pass | 0.14 |
| 34 | Hyderabad | order | no matching menu entry in city | 0.13 |
| 35 | Pune | order | Pass | 0.31 |
| 36 | Chennai | order | Pass | 0.17 |
| 37 | Bengaluru | order | Pass | 0.28 |
| 38 | Mumbai | safe_or_nothing | Pass | 0.16 |
| 39 | Delhi | clarify | Pass | 0.15 |
| 40 | Hyderabad | safe_or_nothing | Pass | 0.15 |
