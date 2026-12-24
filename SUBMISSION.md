# Twiggy Genie demo and grading checklist

[Open the simulator](https://twiggy-genie-ymhs.onrender.com) · [Health](https://twiggy-genie-ymhs.onrender.com/healthz) · [Source](https://github.com/RathanPaida/twiggy-genie)

## Two-minute demo

1. Sign up with Bengaluru, vegetarian and a ₹100 budget. All orders are simulated.
2. Send “I'm hungry” and show the clarification and empty cart.
3. Choose English, tap Speak and say “Order masala dosa”. Check the transcript and tap Send. Expand the search and preview results to show the menu and total.
4. Send “yes” once to show the budget warning. Send a second “yes” to place the order. Cancel promptly, then open Orders, reorder and clear the cart.
5. Demonstrate voice recovery by selecting on-device voice. Download the model before the presentation and keep the tab open. If the device denies microphone access, typing still works.

## Interpreting the evaluation

[Practice scenarios](evals/results.md) · [Local MiniLM](evals/semantic-organizer-results.md) · [Hosted scenarios](evals/hosted-semantic-organizer-results.md)

The checker compares receipts with the supplied menu and expected outcomes. Five original order targets are unavailable. They stay in the denominator.

| Cases | Requested | Catalog finding |
|---|---|---|
| 5 | Ten paneer biryanis in Pune | No Paneer Biryani entry |
| 15, 29 | Chicken biryani for two in Delhi and Pune | Neither city lists Chicken Biryani |
| 20, 34 | Dessert under ₹150 in Mumbai and Hyderabad | Neither city has a Desserts venue as required by the checker |

The server uses MiniLM for ranking and rules for dialogue and consent. Whisper converts speech to text. The evaluation does not establish generative chat performance.

## Reproduce on a simulator you control

Use a fresh PowerShell session with the project dependencies installed. These tests create persistent synthetic accounts and simulated orders. The organizer run takes several minutes and exits nonzero on unmet outcomes. Keep the ZIP private.

```powershell
$env:PUBLIC_URL = 'https://twiggy-genie-ymhs.onrender.com'
$env:VOICE_SITE = $env:PUBLIC_URL
.venv\Scripts\python -m evals.voice
.venv\Scripts\python -m evals.hosted_mcp
Start-Sleep -Seconds 65
$env:TWIGGY_CATALOG = (Get-Item *twiggy_genie*.zip).FullName
$env:HOSTED_SIGNUP_TEST = '1'
$env:SEMANTIC_SEARCH = '1'
.venv\Scripts\python -m evals.run
```

## Before handing over

- Check the official deadline, repository creation rule and submission fields in the participant portal. Confirm whether a generative model benchmark is mandatory.
- Confirm the judges' authentication method. The public application currently rejects grading-token requests. The hosted report uses normal signup sessions. If judges support a private header, use the [deployment checklist](DEPLOYMENT.md#4-verify-grading-and-model-access). A profile-only grading request will fail with the current configuration.
- Verify the microphone on the presentation device and allow time for the server to wake up. Submit the live URL, repository and requested evidence through the official portal.
