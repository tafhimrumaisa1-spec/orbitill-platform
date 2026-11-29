"""Coordinate-specific environmental retrieval. No pilot data substitution.

Bounded in-memory cache is disposable on Render restarts. Requests for the same
provider/coordinate are deduplicated within this process.
"""
from __future__ import annotations
from collections import OrderedDict
from datetime import datetime, timezone
import json
import math
import threading
import time
from .agricultural_insights import agricultural_insights
from .crop_compatibility import crop_screen
from .soilgrids import soil_profile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_cache = OrderedDict()
_lock = threading.Lock()
_provider_slots = threading.BoundedSemaphore(4)
_inflight = {}


def coordinates(lat, lon):
    lat, lon = float(lat), float(lon)
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError('Coordinates must be finite WGS84 degrees.')
    return lat, lon


def retrieve(url, ttl=3600):
    with _lock:
        cached = _cache.get(url)
        if cached and time.time() - cached[0] < ttl:
            return cached[1], True
        event = _inflight.get(url)
        owner = event is None
        if owner:
            event = _inflight[url] = threading.Event()
    if not owner:
        if not event.wait(35):
            raise TimeoutError('Provider request is still pending; retry shortly.')
        with _lock:
            cached = _cache.get(url)
        if cached:
            return cached[1], True
        raise ValueError('The shared provider request failed. Please retry.')
    try:
        if not _provider_slots.acquire(timeout=3):
            raise TimeoutError('Environmental services are busy. Please retry.')
        try:
            with urlopen(Request(url, headers={'User-Agent': 'ORBITILL/0.3 research environmental explorer'}), timeout=25) as response:
                payload = response.read(6_000_001)
            if len(payload) > 6_000_000:
                raise ValueError('Provider response exceeds the supported size.')
            result = json.loads(payload)
        finally:
            _provider_slots.release()
        with _lock:
            _cache[url] = (time.time(), result)
            while len(_cache) > 64:
                _cache.popitem(last=False)
        return result, False
    finally:
        with _lock:
            _inflight.pop(url, None)
            event.set()


def evidence(provider, url, kind, note):
    return {'provider': provider, 'url': url, 'kind': kind, 'retrievedAt': datetime.now(timezone.utc).isoformat(), 'spatialSupport': 'Representative coordinate; gridded regional context', 'limitation': note}


def weather(lat, lon):
    lat, lon = coordinates(lat, lon)
    url = 'https://api.open-meteo.com/v1/forecast?' + urlencode({
        'latitude': lat, 'longitude': lon, 'timezone': 'auto', 'past_days': 7,
        'forecast_days': 7,
        'current': 'temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m',
        'daily': 'temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration,wind_speed_10m_max'})
    raw, cached = retrieve(url, 1800)
    daily = raw.get('daily', {})
    today = raw.get('current', {}).get('time', '')[:10]
    dates = daily.get('time', [])
    past = [i for i, d in enumerate(dates) if d < today]
    future = [i for i, d in enumerate(dates) if d >= today]
    def total(key, indices):
        values = daily.get(key, [])
        selected = [values[i] for i in indices if i < len(values) and values[i] is not None]
        return round(sum(selected), 2) if len(selected) == len(indices) and selected else None
    rain = total('precipitation_sum', future)
    et0 = total('et0_fao_evapotranspiration', future)
    result = {'status': 'completed', 'current': raw.get('current', {}), 'currentUnits': raw.get('current_units', {}),
            'daily': daily, 'dailyUnits': raw.get('daily_units', {}), 'timezone': raw.get('timezone'),
            'water': {'recentRainMm': total('precipitation_sum', past), 'recentDays': len(past), 'forecastRainMm': rain,
                      'forecastDays': len(future), 'forecastET0Mm': et0,
                      'climaticBalanceMm': round(rain-et0, 2) if rain is not None and et0 is not None else None},
            'cacheHit': cached, 'evidence': evidence('Open-Meteo', url, 'Weather model / forecast', 'Recent days are archived weather-model values. Precipitation minus reference ET is climatic context, not irrigation requirement.')}
    result['insights'] = agricultural_insights(result, f'coordinate:{lat:g},{lon:g}')
    return result


def aggregate_climate(parameters, year):
    monthly = []
    for month in range(1, 13):
        prefix = f'{year}{month:02d}'
        record = {'month': month}
        for key, label, mode in [('T2M_MAX','highC','mean'), ('T2M_MIN','lowC','mean'), ('T2M','meanC','mean'), ('PRECTOTCORR','rainMm','sum'), ('ALLSKY_SFC_SW_DWN','solarMJm2Day','mean')]:
            values = [v for d,v in parameters.get(key, {}).items() if d.startswith(prefix) and isinstance(v,(int,float)) and math.isfinite(v) and v != -999]
            expected = __import__('calendar').monthrange(year, month)[1]
            record[label] = round(sum(values) if mode == 'sum' else sum(values)/len(values), 2) if len(values) == expected else None
        monthly.append(record)
    return monthly


def aggregate_reference(parameters, start_year=1991, end_year=2020):
    """Decode POWER monthly means into climatological months and annual series."""
    import calendar
    monthly = []
    annual = []
    for year in range(start_year, end_year + 1):
        row = {'year': year}
        temp_values, rain_values = [], []
        for month in range(1, 13):
            key = f'{year}{month:02d}'
            temp = parameters.get('T2M', {}).get(key)
            rain_rate = parameters.get('PRECTOTCORR', {}).get(key)
            if isinstance(temp, (int, float)) and temp != -999:
                temp_values.append(temp)
            if isinstance(rain_rate, (int, float)) and rain_rate != -999:
                rain_values.append(rain_rate * calendar.monthrange(year, month)[1])
        row['meanTemperatureC'] = round(sum(temp_values) / 12, 2) if len(temp_values) == 12 else None
        row['rainfallMm'] = round(sum(rain_values), 2) if len(rain_values) == 12 else None
        annual.append(row)
    for month in range(1, 13):
        record = {'month': month}
        for key, label in [('T2M_MAX', 'highC'), ('T2M_MIN', 'lowC'), ('T2M', 'meanC'), ('ALLSKY_SFC_SW_DWN', 'solarMJm2Day')]:
            values = [parameters.get(key, {}).get(f'{year}{month:02d}') for year in range(start_year, end_year + 1)]
            values = [v for v in values if isinstance(v, (int, float)) and v != -999]
            record[label] = round(sum(values) / len(values), 2) if len(values) == end_year - start_year + 1 else None
        rain = []
        for year in range(start_year, end_year + 1):
            value = parameters.get('PRECTOTCORR', {}).get(f'{year}{month:02d}')
            if isinstance(value, (int, float)) and value != -999:
                rain.append(value * calendar.monthrange(year, month)[1])
        record['rainMm'] = round(sum(rain) / len(rain), 2) if len(rain) == end_year - start_year + 1 else None
        monthly.append(record)
    temps = [x['meanTemperatureC'] for x in annual if x['meanTemperatureC'] is not None]
    rains = [x['rainfallMm'] for x in annual if x['rainfallMm'] is not None]
    return monthly, annual, {
        'meanTemperatureC': round(sum(temps) / len(temps), 2) if temps else None,
        'meanRainfallMm': round(sum(rains) / len(rains), 2) if rains else None,
        'rainfallRangeMm': [round(min(rains), 2), round(max(rains), 2)] if rains else None,
        'temperatureRangeC': [round(min(temps), 2), round(max(temps), 2)] if temps else None,
    }


def climate(lat, lon):
    lat, lon = coordinates(lat, lon)
    year = datetime.now(timezone.utc).year - 1
    url = 'https://power.larc.nasa.gov/api/temporal/daily/point?' + urlencode({
        'latitude': lat, 'longitude': lon, 'community': 'AG', 'format': 'JSON',
        'start': f'{year}0101', 'end': f'{year}1231', 'time-standard': 'UTC',
        'parameters': 'T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,ALLSKY_SFC_SW_DWN'})
    raw, cached = retrieve(url, 86400)
    parameters = raw.get('properties', {}).get('parameter')
    if not parameters:
        raise ValueError('NASA POWER returned no daily series.')
    reference_url = 'https://power.larc.nasa.gov/api/temporal/monthly/point?' + urlencode({
        'latitude': lat, 'longitude': lon, 'community': 'AG', 'format': 'JSON',
        'start': '1991', 'end': '2020', 'time-standard': 'UTC',
        'parameters': 'T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,ALLSKY_SFC_SW_DWN'})
    reference_raw, reference_cached = retrieve(reference_url, 86400 * 30)
    reference_parameters = reference_raw.get('properties', {}).get('parameter')
    if not reference_parameters:
        raise ValueError('NASA POWER returned no 1991–2020 monthly reference series.')
    reference_monthly, annual, summary = aggregate_reference(reference_parameters)
    recent = aggregate_climate(parameters, year)
    recent_temp = [x['meanC'] for x in recent if x['meanC'] is not None]
    recent_rain = [x['rainMm'] for x in recent if x['rainMm'] is not None]
    comparison = {
        'year': year,
        'meanTemperatureC': round(sum(recent_temp) / len(recent_temp), 2) if len(recent_temp) == 12 else None,
        'rainfallMm': round(sum(recent_rain), 2) if len(recent_rain) == 12 else None,
    }
    comparison['temperatureDifferenceC'] = round(comparison['meanTemperatureC'] - summary['meanTemperatureC'], 2) if comparison['meanTemperatureC'] is not None and summary['meanTemperatureC'] is not None else None
    comparison['rainfallDifferenceMm'] = round(comparison['rainfallMm'] - summary['meanRainfallMm'], 2) if comparison['rainfallMm'] is not None and summary['meanRainfallMm'] is not None else None
    return {'status': 'completed', 'period': f'{year}-01-01 / {year}-12-31',
            'analysisKind': f'{year} compared with the 1991–2020 climatological reference',
            'monthly': recent, 'recent': {'year': year, 'monthly': recent},
            'reference': {'period': '1991–2020', 'monthly': reference_monthly, 'annual': annual, 'annualSummary': summary},
            'comparison': comparison, 'parameters': raw.get('parameters', {}), 'cacheHit': cached and reference_cached,
            'evidence': evidence('NASA POWER', reference_url, 'Historical gridded meteorology', '1991–2020 monthly climatology and annual variability are derived from POWER monthly means. Monthly precipitation rates (mm/day) are multiplied by calendar days. The recent comparison year uses complete daily values. A user polygon does not improve native grid resolution.')}


def soil(lat, lon):
    lat, lon = coordinates(lat, lon)
    return soil_profile(lat, lon)


def crops(lat, lon):
    lat, lon = coordinates(lat, lon)
    climate_result = climate(lat, lon)
    soil_result = None
    soil_message = None
    try:
        soil_result = soil_profile(lat, lon)
    except Exception as exc:
        soil_message = 'SoilGrids could not be retrieved; the assessment continues with climate evidence only.'
    result = crop_screen(climate_result, soil_result)
    result['soilStatus'] = soil_result.get('status') if soil_result else 'unavailable'
    result['soilMessage'] = soil_message
    return result


def search(query):
    query = str(query).strip()[:160]
    if len(query) < 2:
        return {'results': []}
    url = 'https://geocoding-api.open-meteo.com/v1/search?' + urlencode({'name': query, 'count': 8, 'language': 'en', 'format': 'json'})
    raw, _ = retrieve(url, 86400)
    return {'results': raw.get('results', []), 'attribution': 'Open-Meteo geocoding / GeoNames', 'limitation': 'Place-name search; street-address coverage is not guaranteed.'}
