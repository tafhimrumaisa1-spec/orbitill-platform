# FieldPilot backend and local testing

FieldPilot is a bounded conversational layer over existing ORBITILL scientific services. It does not execute model-generated code or arbitrary URLs. The Groq model may select only server-defined tools, and plot coordinates come only from the currently selected ORBITILL plot context. Raw plot geometry is never sent to Groq.

## Model and secret configuration

The default model identifier is **`qwen/qwen3.8-27b`**. It is a current Groq production model with parallel local tool-calling support, verified against Groq's model and tool-use documentation on 2026-11-29. Override it only in the backend environment with `GROQ_MODEL`, after re-verifying provider support. The API key is read from `GROQ_API_KEY` by `services/science_api/fieldpilot.py`; it is never returned by the API or included in frontend code.

For Render, add these environment variables to the Web Service and redeploy:

```text
GROQ_API_KEY=<secret value entered in Render>
GROQ_MODEL=qwen/qwen3.8-27b
```

Do not put the key in `.env.example`, browser storage, JavaScript, a URL, a screenshot or a commit.

## Local test

In PowerShell, set the secret only for the current terminal and run the existing server:

```powershell
$env:GROQ_API_KEY = Read-Host 'Groq API key'
$env:GROQ_MODEL = 'qwen/qwen3.8-27b'
.\run_local.ps1
```

Open `http://127.0.0.1:8400/plot.html`, select or load a plot and use FieldPilot below the farm-context controls. A backend-only readiness check is available at `http://127.0.0.1:8400/api/fieldpilot/status`; it reports configuration and model but never the key.

API smoke test from a second PowerShell terminal:

```powershell
$body = @{
  plotContext = @{ id='local-test'; name='Barind test'; centroid=@(88.640764,24.419836); areaHectares=2.5; countryCode='BD'; regionId='BD-RAJ-BARIND' }
  messages = @(@{ role='user'; content='What should I monitor this week?' })
  language = 'en'
} | ConvertTo-Json -Depth 6
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8400/api/fieldpilot/chat' -ContentType 'application/json' -Body $body
```

The registered evaluation set contains 24 English and Bangla cases across weather, soil, crops, water, unsupported capabilities and safety boundaries:

```powershell
python scripts/evaluate_fieldpilot.py
python scripts/evaluate_fieldpilot.py --live --output fieldpilot-evaluation.json
```

The live command consumes Groq and provider requests. Review its output manually for scientific grounding; tool-name matching is not a substitute for judging answer quality.

## Runtime boundaries

- Maximum 14 recent messages, 2,400 characters per message, three model iterations and six tool calls.
- Server rate limit: 20 chat requests per client address per 10 minutes.
- SoilGrids failure does not prevent climate-based crop screening.
- RootShift rotation comparison is exposed only for `BD-RAJ-BARIND`.
- Disaster risk, exact drought prediction and live ENSO outlook remain explicitly unavailable.
- Official warnings, chemical rates, guaranteed yields and financial outcomes require authoritative local evidence outside this assistant.
