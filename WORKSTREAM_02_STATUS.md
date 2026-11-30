# Workstream 02 status — FieldPilot

## Implemented

- Backend-only Groq integration using `GROQ_API_KEY` and configurable `GROQ_MODEL`.
- Default production model: `qwen/qwen3.8-27b`, verified for parallel local tool use on 2026-11-29.
- Bounded local-tool loop over ORBITILL weather, forecast, NASA POWER climate, SoilGrids, crop compatibility, water context, monitoring context and evidence metadata.
- Barind-only RootShift comparison gate; unsupported disaster, drought-prediction and ENSO capabilities are disclosed rather than fabricated.
- Shared selected-plot context with raw geometry omitted from model requests.
- Farmer-facing English/Bangla chat, adaptive prompts, stop/new controls, per-plot history, tool activity, evidence cards and limitations.
- Backend request-size controls, per-client rate limiting, generic provider errors and configuration status without secret disclosure.
- 24-case evaluation register and focused automated safety/tool-loop tests.

## Verification limits

The automated tool-loop uses a deterministic fake Groq client. A real Groq completion was not run because no secret is stored in this workspace. After `GROQ_API_KEY` is set on Render, run the live evaluation or exercise the deployed chat and review answers manually. External providers may be unavailable or rate-limited; FieldPilot must report those failures without substitute values.

## Changed files

- `services/science_api/fieldpilot.py`
- `services/science_api/server.py`
- `apps/web/fieldpilot.js`
- `apps/web/plot.js`
- `apps/web/plot.css`
- `tests/test_fieldpilot.py`
- `tests/fieldpilot_cases.json`
- `scripts/evaluate_fieldpilot.py`
- `.env.example`, `FIELD_PILOT.md`, `DEPLOYMENT.md`, `vercel.json`
