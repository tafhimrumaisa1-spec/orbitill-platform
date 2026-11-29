"""Small, transparent SoilGrids WCS sampler.

Values are modelled 250 m predictions, not field samples.  A 3 x 3 WCS
window is sampled around the plot representative point and the median of
valid cells is reported.  SoilGrids' published scale factors are decoded.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from io import BytesIO
import math
from statistics import median
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image

DEPTH = "0-5cm"
PROPERTIES = {
    "phh2o": ("Soil pH in water", "pH", 10.0),
    "sand": ("Sand", "%", 10.0),
    "silt": ("Silt", "%", 10.0),
    "clay": ("Clay", "%", 10.0),
    "soc": ("Soil organic carbon", "g/kg", 10.0),
    "bdod": ("Bulk density", "kg/dm³", 100.0),
}
_cache: dict[tuple[float, float], tuple[float, dict]] = {}
_inflight: dict[tuple[float, float], threading.Event] = {}
_lock = threading.Lock()


def _coverage_url(prop: str, quantile: str, lat: float, lon: float) -> str:
    # Roughly 3 km is deliberately wider than one native cell and gives the
    # tiny response some resilience to no-data pixels near coasts.
    delta = 0.015
    params = {
        "SERVICE": "WCS", "VERSION": "1.0.0", "REQUEST": "GetCoverage",
        "COVERAGE": f"{prop}_{DEPTH}_{quantile}", "CRS": "EPSG:4326",
        "BBOX": f"{lon-delta},{lat-delta},{lon+delta},{lat+delta}",
        "WIDTH": "3", "HEIGHT": "3", "FORMAT": "GEOTIFF_INT16",
    }
    return f"https://maps.isric.org/mapserv?map=/map/{prop}.map&{urlencode(params)}"


def _sample(prop: str, quantile: str, lat: float, lon: float) -> tuple[float | None, str]:
    url = _coverage_url(prop, quantile, lat, lon)
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "ORBITILL/0.4 research soil sampler"}), timeout=45) as response:
                payload = response.read(2_000_001)
            if len(payload) > 2_000_000:
                raise ValueError("SoilGrids response exceeded the supported size.")
            image = Image.open(BytesIO(payload))
            values = [float(value) for value in image.getdata() if -30000 < float(value) < 30000 and math.isfinite(value)]
            return (median(values) if values else None), url
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    raise last_error


def soil_profile(lat: float, lon: float) -> dict:
    key = (round(lat, 4), round(lon, 4))
    with _lock:
        cached = _cache.get(key)
        if cached and time.time() - cached[0] < 86400 * 30:
            return cached[1]
        event = _inflight.get(key)
        owner = event is None
        if owner:
            event = _inflight[key] = threading.Event()
    if not owner:
        if not event.wait(70):
            raise TimeoutError("SoilGrids retrieval is still pending; retry shortly.")
        with _lock:
            cached = _cache.get(key)
        if cached:
            return cached[1]
        raise ValueError("The shared SoilGrids request failed.")
    try:
        result = _soil_profile_uncached(lat, lon)
        with _lock:
            _cache[key] = (time.time(), result)
            if len(_cache) > 32:
                oldest = min(_cache, key=lambda item: _cache[item][0])
                _cache.pop(oldest, None)
        return result
    finally:
        with _lock:
            _inflight.pop(key, None)
            event.set()


def _soil_profile_uncached(lat: float, lon: float) -> dict:
    jobs = {}
    results: dict[str, dict] = {key: {} for key in PROPERTIES}
    with ThreadPoolExecutor(max_workers=2) as executor:
        for prop in PROPERTIES:
            for quantile in ("Q0.5", "uncertainty"):
                jobs[executor.submit(_sample, prop, quantile, lat, lon)] = (prop, quantile)
        for future in as_completed(jobs):
            prop, quantile = jobs[future]
            try:
                value, url = future.result()
                results[prop][quantile] = value
                results[prop]["url"] = url
            except Exception as exc:
                results[prop].setdefault("errors", []).append(f"{quantile}: {type(exc).__name__}")

    characteristics = []
    for prop, (label, unit, scale) in PROPERTIES.items():
        record = results[prop]
        q50 = record.get("Q0.5")
        uncertainty = record.get("uncertainty")
        characteristics.append({
            "id": prop,
            "name": label,
            "value": round(q50 / scale, 2) if q50 is not None else None,
            "unit": unit,
            "relativeUncertainty": round(uncertainty / 10.0, 2) if uncertainty is not None else None,
            "uncertaintyDefinition": "(Q0.95 − Q0.05) / Q0.50; lower values indicate a narrower model prediction interval",
            "retrievalGaps": record.get("errors", []),
        })
    if not any(item["value"] is not None for item in characteristics):
        raise ValueError("SoilGrids returned no decodable surface-property estimates.")
    source_url = "https://docs.isric.org/globaldata/soilgrids/"
    return {
        "status": "completed",
        "depth": "0–5 cm",
        "nativeResolution": "250 m model grid",
        "sampling": "Median of valid cells in a 3 × 3 WCS window around the representative coordinate",
        "characteristics": characteristics,
        "evidence": {
            "provider": "ISRIC SoilGrids 2.0", "url": source_url,
            "kind": "Modelled global soil properties",
            "retrievedAt": datetime.now(timezone.utc).isoformat(),
            "spatialSupport": "250 m grid predictions at 0–5 cm depth; sampled near the plot representative coordinate",
            "limitation": "Model predictions with uncertainty, not a laboratory soil test. A plot can vary within and between grid cells; salinity, drainage and contamination are not assessed here.",
            "license": "CC BY 4.0",
        },
    }
