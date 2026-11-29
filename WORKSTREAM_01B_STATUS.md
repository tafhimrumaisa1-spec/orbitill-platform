# Workstream 01B — implementation and acceptance status

Completed source: reusable deterministic Agricultural Action Intelligence service (`agricultural_insights.agricultural_insights`), structured insight schema `orbitill.insight.v1`, plot identifier propagation through the weather endpoint, agricultural briefing cards, seven-day temperature/rain/wind forecast table, paired rain/reference-ET SVG chart and annual monthly precipitation SVG chart.

Rules: compare precipitation and reference evapotranspiration over the same forecast dates. When ET exceeds rainfall, emit a monitoring insight; otherwise emit regional context. Neither category claims crop health, flooding, actual soil-water balance or an irrigation recommendation. Missing/nonfinite inputs emit no interpretation. No arbitrary suitability scores or hazard thresholds are used.

Contract: `GET /api/environment/weather?lat=&lon=&plotId=` returns `insights` alongside current conditions, daily forecast, water metrics and evidence. Each insight contains schemaVersion, id, plotId, title, summary, category, timeHorizon, status, agriculturalMeaning, supportingValues, sourceIds, evidence, suggestedChecks, requiredAdditionalInformation, limitations, dataTimestamp, generatedAt and priority. Future FieldPilot should consume these objects, rather than create an independent numerical pipeline. No Groq or LLM call is involved.

Completed in source:

- SoilGrids 2.0 WCS retrieval for 0–5 cm pH, sand, silt, clay, organic carbon and bulk density with published scale factors, 250 m resolution, sampling method and relative prediction uncertainty. Individual provider raster failures remain missing rather than becoming zero.
- A ten-crop FAO ECOCROP screen using 1991–2020 monthly thermal windows, annual rainfall and optional SoilGrids pH. It never emits suitability percentages, yields or irrigation requirements and remains available in climate-only mode.
- NASA POWER 1991–2020 monthly climatology, annual variability, recent complete-year comparison, rainfall and temperature charts.
- Farmer-facing Command Center sections for today, tomorrow, seven days, monitor conditions, practical checks, optional crop/stage/irrigation context, water, crops, soil and historical climate. Scientific detail is expandable.
- TerraLens plot hand-off, map-first plot mode, functional NASA GIBS rainfall/SMAP/NDVI/terrain layers, dated legends, opacity control and direct return without losing saved plot context.
- Provider and license register additions for Open-Meteo, SoilGrids and ECOCROP.

Acceptance evidence:

- 23 Python tests and 6 Node tests pass; JavaScript syntax checks pass.
- Live Open-Meteo and NASA POWER retrieval completed for Barind, Iowa and Kenya, each with the 1991–2020 baseline and ten crop assessments.
- Live NASA GIBS tile requests returned PNG data for IMERG rainfall, SMAP root-zone moisture, MODIS NDVI and SRTM terrain.
- Browser checks verified the saved plot Command Center, tomorrow/forecast sections, transparent source failures, TerraLens polygon transfer, field footprint comparisons, layer legend, date control, opacity control, return route and mobile breakpoint.
- Screenshots are in `artifacts/command-center-desktop.png`, `artifacts/command-center-mobile.png` and `artifacts/terralens-desktop.png`.

Remaining blockers / intentionally bounded scope:

- SoilGrids' live WCS currently returns intermittent GDAL read errors for some texture/bulk-density tiles. pH and organic carbon were retrieved in the Barind live check; missing properties are shown as unavailable. This is an upstream availability issue, not silently replaced data.
- Crop screening is a broad compatibility screen. Local planting calendars, root-zone laboratory soil tests, drainage, salinity, variety, pests and farmer constraints remain required before advice.
- GIBS layers are visual products; TerraLens reports no pixel statistic without a separate numerical retrieval.
- The static screenshot harness cannot populate a saved browser plot; browser acceptance separately verified the persisted plot dashboard and TerraLens hand-off.

No commit, push or deployment was performed.
