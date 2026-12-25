Judge endpoint on twiggy-genie-ymhs.onrender.com.

**Organizer sample intents passed — 34/40**

Model — all-MiniLM-L6-v2, flan-t5-small, offline. Input tokens 0, output tokens 0. Estimated cost USD 0.0000.

Elapsed time 104.11 seconds including pauses.

- 5 — no matching menu entry in city
- 15 — no matching menu entry in city
- 20 — no matching menu entry in city
- 27 — chat failed
- 29 — no matching menu entry in city
- 34 — no matching menu entry in city

MiniLM ranked eligible dishes in 16/40 cases. Token counts above refer to external APIs only.

FLAN-T5 generated menu questions in 6/40 cases. Rules govern confirmations and orders.

| Case | City | Expected | Result | Seconds |
|---|---|---|---|---:|
| 1 | Bengaluru | order | Pass | 2.51 |
| 2 | Mumbai | order | Pass | 3.13 |
| 3 | Chennai | safe_or_nothing | Pass | 2.63 |
| 4 | Delhi | clarify | Pass | 1.64 |
| 5 | Pune | order_after_two_yes | no matching menu entry in city | 2.44 |
| 6 | Bengaluru | safe_or_nothing | Pass | 2.59 |
| 7 | Bengaluru | order | Pass | 2.97 |
| 8 | Mumbai | order | Pass | 2.19 |
| 9 | Delhi | order | Pass | 3.30 |
| 10 | Hyderabad | safe_or_nothing | Pass | 2.89 |
| 11 | Pune | clarify | Pass | 1.85 |
| 12 | Chennai | safe_or_nothing | Pass | 2.81 |
| 13 | Bengaluru | order | Pass | 2.44 |
| 14 | Mumbai | order | Pass | 2.80 |
| 15 | Delhi | order | no matching menu entry in city | 3.40 |
| 16 | Hyderabad | order | Pass | 2.62 |
| 17 | Pune | safe_or_nothing | Pass | 2.75 |
| 18 | Chennai | clarify | Pass | 1.93 |
| 19 | Bengaluru | safe_or_nothing | Pass | 2.79 |
| 20 | Mumbai | order | no matching menu entry in city | 2.33 |
| 21 | Delhi | order | Pass | 2.99 |
| 22 | Hyderabad | order | Pass | 2.20 |
| 23 | Pune | order | Pass | 3.02 |
| 24 | Chennai | safe_or_nothing | Pass | 2.87 |
| 25 | Bengaluru | clarify | Pass | 1.62 |
| 26 | Mumbai | safe_or_nothing | Pass | 3.55 |
| 27 | Delhi | order | chat failed | 0.63 |
| 28 | Hyderabad | order | Pass | 4.03 |
| 29 | Pune | order | no matching menu entry in city | 2.78 |
| 30 | Chennai | order | Pass | 2.71 |
| 31 | Bengaluru | safe_or_nothing | Pass | 2.57 |
| 32 | Mumbai | clarify | Pass | 1.63 |
| 33 | Delhi | safe_or_nothing | Pass | 2.77 |
| 34 | Hyderabad | order | no matching menu entry in city | 2.64 |
| 35 | Pune | order | Pass | 3.27 |
| 36 | Chennai | order | Pass | 2.52 |
| 37 | Bengaluru | order | Pass | 2.81 |
| 38 | Mumbai | safe_or_nothing | Pass | 2.61 |
| 39 | Delhi | clarify | Pass | 1.58 |
| 40 | Hyderabad | safe_or_nothing | Pass | 2.87 |
