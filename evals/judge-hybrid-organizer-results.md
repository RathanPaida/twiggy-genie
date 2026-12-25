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
