# Workstream 01 — development checkpoint

Status: incomplete; not approved for push or deployment.

## Implemented in this branch

- `plot.html`, `plot.css`, `plot.js`: independent global map workspace using the already vendored MapLibre renderer, OpenStreetMap streets, coordinate entry, place search, seven sample locations, polygon draw/finish/undo/delete, draggable corners, server-side TerraLens validation, area display, name, local persistence, initial Command Center and live per-provider progress.
- `plot-context.js`: versioned browser context. Downstream model execution still retains its own applicability restrictions.
- `global_environment.py`: global Open-Meteo weather/forecast and recent archived model precipitation; NASA POWER previous complete year; complete-month aggregation; bounded process cache, deduplication, concurrency limit and timeouts. No pilot substitution.
- TerraLens accepts saved plot geometry when linked with `plot=1`, with return navigation.
- Existing Barind endpoint and calculations are unchanged.

## Executed verification

- Node integration suite: 6 passed (includes two plot-context tests).
- `node --check apps/web/plot.js`: passed.
- Browser: map rendered; four-corner polygon validated (108.7463 ha); Confirm opened Command Center; real weather and NASA POWER completed for 24.419836, 88.640764. Forecast rain, reference ET and monthly 2025 climate displayed.
- Local HTTP `/plot.html`: 200.
- Python integration suite: 18 passed, including the new climate completeness and invalid-coordinate tests.
- Real provider checks: both weather and climate completed for Barind, Iowa, coastal Bangladesh and Punjab (eight requests).
- Mobile dashboard checked at 390×844: content reflowed with no document horizontal overflow. Full mobile drawing/keyboard acceptance remains outstanding.
- Reload restored the saved polygon and dashboard. TerraLens transferred the 108.7 ha polygon, zoomed to it and offered Return to Command Center. A URL synchronization defect found in that test was fixed.
- Provider-failure, cache/concurrency and full geometry interaction acceptance checks remain outstanding.

## Reference investigation and reuse register

Reference cloned separately to `C:\ORBITILL\reference-home-grown` from https://github.com/alinausova/nasa-space-apps-2025-home-grown.
Inspected package manifest, place-search implementation, climate retrieval and Landsat module. It uses Svelte/Mapbox and a heavier geospatial Python Landsat stack. No top-level LICENSE was found in the checkout; copyright/release terms, PR 39, full dependency licensing and contribution history remain unverified. No reference source code, imagery or branding has been copied. New implementation is independently authored using ORBITILL's vendored MapLibre and existing field validator.

## Sources and methodology

- NASA POWER daily API: https://power.larc.nasa.gov/docs/services/api/temporal/daily/ . Request URL, retrieval time and parameter metadata are returned. Single-year annual profile is explicitly not a long-term normal. Monthly precipitation totals and temperature/solar means require all calendar days. Native values are representative grid context.
- Open-Meteo: https://open-meteo.com/en/docs . Current and forecast weather-model values, units, timezone and retrieval URL retained. Water outlook uses provider FAO reference ET and precipitation; their difference is not an irrigation requirement. Recent past is archived model output.
- Open-Meteo geocoding / GeoNames: place-name search only; precise street-address autocomplete is not implemented.
- OpenStreetMap raster: attribution displayed. Tile usage policy and production traffic suitability still require review.
- Provider licensing/commercial terms must be finalized before publication. No credentials added.

## Still required by the brief

- Supported soil retrieval, sourced crop catalogue/rules and compatibility explanations.
- Long-term historical climatology, variability, dry spells, heat and seasonal water indicators; more POWER variables and existing EarthSync normalization adapter reuse.
- Annual visualization, administrative labels, satellite base-map option, keyboard polygon editor, search suggestions, scanning display and eight real task stages.
- Durable analysis/evidence contracts, per-source retry, stale-data metadata, analysis timestamp and expanded input validation; browser cancellation currently cancels client requests only.
- RootShift/FutureFields plot applicability handoff and complete TerraLens usability review. Module contexts beyond TerraLens are not unified yet.
- FieldPilot and Disaster Engine formal contracts; full guided onboarding integration.
- Landsat/P2 integration, cloud/pixel provenance.
- Render resource assessment, provider terms, screenshots, startup script repair and full regression/acceptance suite.
- Homepage default CTAs intentionally still point at the existing experience until the replacement meets acceptance criteria. New preview is `/plot.html`.
