"""Evidence-bounded crop climate screening using FAO ECOCROP ranges."""
from __future__ import annotations

import math

# ECOCROP values: optimal and absolute temperature, annual rainfall and pH.
# These are environmental envelopes, not yield functions or recommendations.
CROPS = [
    ("rice", "Rice", "Oryza sativa", "Warm / wet-season crop", 20, 30, 10, 36, 1500, 2000, 1000, 4000, 5.5, 7, 4.5, 9, 1574),
    ("wheat", "Wheat", "Triticum aestivum", "Cool-season crop", 15, 23, 5, 27, 750, 900, 300, 1600, 6, 7, 5.5, 8.5, 2114),
    ("maize", "Maize", "Zea mays", "Warm-season crop", 18, 33, 10, 47, 600, 1200, 400, 1800, 5, 7, 4.5, 8.5, 238663),
    ("soybean", "Soybean", "Glycine max", "Warm-season crop", 20, 33, 10, 38, 600, 1500, 450, 1800, 5.5, 6.5, 4.5, 8.4, 1150),
    ("chickpea", "Chickpea", "Cicer arietinum", "Cool / dry-season crop", 15, 29, 7, 35, 600, 1000, 300, 1800, 6, 8.5, 4.7, 9.5, 2479),
    ("lentil", "Lentil", "Lens culinaris", "Cool-season crop", 15, 29, 5, 32, 600, 1000, 250, 2500, 5.5, 7.5, 4.5, 8.2, 7209),
    ("sorghum", "Sorghum", "Sorghum bicolor", "Warm-season crop", 22, 35, 8, 40, 400, 600, 300, 700, 5.5, 7.5, 5, 8, 48747),
    ("potato", "Potato", "Solanum tuberosum", "Cool-season crop", 15, 25, 7, 30, 500, 800, 250, 2000, 5, 6.2, 4.2, 8.5, 1971),
    ("sunflower", "Sunflower", "Helianthus annuus", "Warm-season crop", 17, 34, 5, 45, 600, 1000, 300, 1600, 6, 7.5, 5.5, 8, 1191),
    ("mustard", "Indian mustard", "Brassica juncea", "Cool-season crop", 15, 28, 7, 40, 700, 2400, 500, 4200, 5.5, 6.5, 5, 8, 548),
]


def _dimension(name, value, optimal_low, optimal_high, absolute_low, absolute_high, unit):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return {"name": name, "status": "unknown", "text": f"{name} evidence is unavailable."}
    shown = f"{value:.1f} {unit}".strip()
    if optimal_low <= value <= optimal_high:
        return {"name": name, "status": "supporting", "text": f"{shown} is within ECOCROP's optimal envelope ({optimal_low}–{optimal_high} {unit})."}
    if absolute_low <= value <= absolute_high:
        return {"name": name, "status": "monitor", "text": f"{shown} is outside the optimal envelope but within ECOCROP's absolute envelope ({absolute_low}–{absolute_high} {unit})."}
    return {"name": name, "status": "constraint", "text": f"{shown} is outside ECOCROP's absolute envelope ({absolute_low}–{absolute_high} {unit})."}


def _thermal_window(monthly, optimal_low, optimal_high, absolute_low, absolute_high):
    values = [item.get("meanC") for item in monthly]
    def longest(low, high):
        best = run = 0
        for value in values + values[:5]:
            run = run + 1 if isinstance(value, (int, float)) and low <= value <= high else 0
            best = min(12, max(best, run))
        return best
    optimal = longest(optimal_low, optimal_high)
    absolute = longest(absolute_low, absolute_high)
    if optimal >= 3:
        status = "supporting"
        text = f"The 1991–2020 monthly pattern has {optimal} consecutive months within ECOCROP's optimal {optimal_low}–{optimal_high} °C envelope."
    elif absolute >= 2:
        status = "monitor"
        text = f"A thermal window exists ({absolute} consecutive months in the absolute {absolute_low}–{absolute_high} °C envelope), but fewer than three months are in the optimal range."
    else:
        status = "constraint"
        text = f"No two-month thermal window falls inside ECOCROP's absolute {absolute_low}–{absolute_high} °C envelope."
    return {"name": "Seasonal thermal window", "status": status, "text": text}


def crop_screen(climate: dict, soil: dict | None = None) -> dict:
    annual = climate.get("reference", {}).get("annualSummary", {})
    rain = annual.get("meanRainfallMm")
    monthly = climate.get("reference", {}).get("monthly", [])
    ph = None
    if soil and soil.get("status") == "completed":
        ph = next((x.get("value") for x in soil.get("characteristics", []) if x.get("id") == "phh2o"), None)
    assessments = []
    for crop in CROPS:
        (crop_id, name, scientific, season, to1, to2, ta1, ta2, ro1, ro2, ra1, ra2, po1, po2, pa1, pa2, ecocrop_id) = crop
        factors = [
            _thermal_window(monthly, to1, to2, ta1, ta2),
            _dimension("Long-term annual rainfall", rain, ro1, ro2, ra1, ra2, "mm"),
        ]
        if ph is not None:
            factors.append(_dimension("Surface-soil pH estimate", ph, po1, po2, pa1, pa2, "pH"))
        statuses = {x["status"] for x in factors}
        if "constraint" in statuses:
            assessment = "Climate or pH constraint identified"
            level = "constraint"
        elif "monitor" in statuses:
            assessment = "Potentially compatible — local checks needed"
            level = "monitor"
        elif "unknown" in statuses:
            assessment = "Incomplete evidence"
            level = "unknown"
        else:
            assessment = "Favourable broad environmental indicators"
            level = "supporting"
        assessments.append({
            "id": crop_id, "name": name, "scientificName": scientific,
            "season": season, "assessment": assessment, "level": level,
            "factors": factors,
            "completeness": "Climate + SoilGrids surface pH" if ph is not None else "Climate only",
            "additionalChecks": ["Local crop calendar and recent seasonal forecast", "Field soil texture, drainage and salinity", "Root-zone pH and fertility", "Water access, pests and locally suitable varieties"],
            "sourceUrl": f"https://ecocrop.apps.fao.org/ecocrop/srv/en/dataSheet?id={ecocrop_id}",
        })
    order = {"supporting": 0, "monitor": 1, "unknown": 2, "constraint": 3}
    assessments.sort(key=lambda item: (order[item["level"]], item["name"]))
    return {
        "status": "completed", "catalogueSize": len(assessments), "assessments": assessments,
        "method": "Screening compares 1991–2020 monthly temperature windows and mean annual rainfall, plus SoilGrids surface pH when available, with FAO ECOCROP environmental envelopes. A transparent screening rule requires at least three consecutive optimal-temperature months for a supporting thermal factor, or two months inside the absolute range for a monitor factor.",
        "limitations": ["This is a broad environmental compatibility screen, not a suitability percentage, yield prediction, planting recommendation or irrigation requirement.", "Climate normals can conceal planting-date weather, extremes and rainfall timing. The named season is indicative; local calendars must be confirmed.", "ECOCROP is a legacy FAO database and its ranges require local agronomic validation."],
        "evidence": {"provider": "FAO ECOCROP", "url": "https://www.fao.org/geospatial/data-and-tools/data-portals/ecocrop/", "kind": "Documented crop environmental requirements", "spatialSupport": "Crop environmental envelopes; applied to coordinate-specific climate and optional soil evidence", "limitation": "Environmental envelopes do not establish local agronomic suitability or expected yield."},
    }
