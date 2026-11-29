"""Deterministic agricultural briefing, schema orbitill.insight.v1.

Rules compare forecast precipitation with provider reference ET over identical
dates. They describe climatic demand only, with no crop stress/irrigation claim.
There are no learned scores, hazard probabilities or intervention prescriptions.
"""
import math


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def agricultural_insights(weather, plot_id):
    """Return prioritized evidence-linked objects for a plot's weather response."""
    water = weather.get('water', {})
    rain, et0 = water.get('forecastRainMm'), water.get('forecastET0Mm')
    days = water.get('forecastDays')
    source = weather.get('evidence', {})
    if not finite(rain) or not finite(et0) or not isinstance(days, int) or days < 1:
        return []
    deficit = et0 > rain
    return [{
        'schemaVersion': 'orbitill.insight.v1',
        'id': f'{plot_id}:forecast-water-balance', 'plotId': plot_id,
        'title': 'Atmospheric demand exceeds forecast rain' if deficit else 'Forecast rain meets or exceeds reference demand',
        'summary': f'Over the next {days} days, forecast rainfall totals {rain:g} mm and reference evapotranspiration totals {et0:g} mm.',
        'category': 'water', 'timeHorizon': f'Next {days} days',
        'status': 'monitor' if deficit else 'context',
        'agriculturalMeaning': 'Rainfall may not replace atmospheric water demand during this period.' if deficit else 'The forecast supplies regional water context; timing, runoff and soil storage still determine how much rain a crop can use.',
        'supportingValues': [{'name': 'Forecast precipitation', 'value': rain, 'unit': 'mm'}, {'name': 'Reference evapotranspiration', 'value': et0, 'unit': 'mm'}],
        'sourceIds': ['open-meteo-forecast'], 'evidence': [source],
        'suggestedChecks': ['Check actual soil moisture and crop stage before making irrigation decisions.', 'Review water availability and monitor changes in the forecast.'] if deficit else ['Check drainage and rainfall timing alongside field conditions.', 'Use local soil observations before changing irrigation.'],
        'requiredAdditionalInformation': ['Crop and growth stage', 'Root-zone soil water', 'Effective rainfall and runoff', 'Irrigation access and efficiency'],
        'limitations': ['Reference ET describes a standardized reference surface.', 'This comparison is not actual soil-water balance, crop stress, a hazard warning or an irrigation prescription.', 'Gridded forecasts do not measure your field.'],
        'dataTimestamp': weather.get('current', {}).get('time'),
        'generatedAt': source.get('retrievedAt'), 'priority': 1 if deficit else 2,
    }]
