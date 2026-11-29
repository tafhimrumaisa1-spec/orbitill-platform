import calendar
import math
import unittest
from services.science_api.global_environment import aggregate_climate, aggregate_reference, coordinates
from services.science_api.crop_compatibility import crop_screen


class GlobalEnvironmentTests(unittest.TestCase):
    def test_invalid_coordinates(self):
        for lat, lon in [(91, 0), (0, 181), (math.nan, 0), (0, math.inf)]:
            with self.assertRaises(ValueError):
                coordinates(lat, lon)

    def test_complete_month_sum_and_mean(self):
        rain = {f'202501{d:02d}': 2 for d in range(1, 32)}
        result = aggregate_climate({'PRECTOTCORR': rain, 'T2M_MAX': rain}, 2025)
        self.assertEqual(result[0]['rainMm'], 62)
        self.assertEqual(result[0]['highC'], 2)
        self.assertIsNone(result[1]['rainMm'])

    def test_missing_value_does_not_become_zero(self):
        values = {f'202502{d:02d}': 1 for d in range(1, 29)}
        values['20250202'] = -999
        result = aggregate_climate({'PRECTOTCORR': values}, 2025)
        self.assertIsNone(result[1]['rainMm'])

    def test_reference_converts_monthly_rain_rate_to_total(self):
        params = {name: {} for name in ('T2M', 'T2M_MAX', 'T2M_MIN', 'PRECTOTCORR', 'ALLSKY_SFC_SW_DWN')}
        for year in range(1991, 2021):
            for month in range(1, 13):
                key = f'{year}{month:02d}'
                for name in ('T2M', 'T2M_MAX', 'T2M_MIN', 'ALLSKY_SFC_SW_DWN'):
                    params[name][key] = 20
                params['PRECTOTCORR'][key] = 1
        monthly, annual, summary = aggregate_reference(params)
        self.assertEqual(monthly[0]['rainMm'], 31)
        self.assertIn(annual[0]['rainfallMm'], (365, 366))
        self.assertAlmostEqual(summary['meanTemperatureC'], 20)

    def test_crop_screen_remains_available_without_soil(self):
        climate = {'reference': {'annualSummary': {'meanTemperatureC': 25, 'meanRainfallMm': 1200}, 'monthly': [{'meanC': 25} for _ in range(12)]}}
        result = crop_screen(climate, None)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['catalogueSize'], 10)
        self.assertTrue(all(item['completeness'] == 'Climate only' for item in result['assessments']))
        self.assertTrue(all('score' not in item and 'percentage' not in item for item in result['assessments']))
