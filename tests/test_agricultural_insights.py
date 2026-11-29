import unittest
from services.science_api.agricultural_insights import agricultural_insights


class InsightTests(unittest.TestCase):
    def fixture(self, rain, et0):
        return {'water': {'forecastRainMm': rain, 'forecastET0Mm': et0, 'forecastDays': 7}, 'current': {'time': '2026-11-29T12:00'}, 'evidence': {'provider': 'Open-Meteo', 'retrievedAt': '2026-11-29T12:01Z'}}

    def test_demand_exceeds_rain(self):
        insight = agricultural_insights(self.fixture(0, 20), 'plot-a')[0]
        self.assertEqual(insight['plotId'], 'plot-a')
        self.assertEqual(insight['status'], 'monitor')
        self.assertTrue(insight['suggestedChecks'])
        self.assertTrue(insight['limitations'])

    def test_wet_conditions_change_interpretation(self):
        insight = agricultural_insights(self.fixture(30, 20), 'plot-b')[0]
        self.assertEqual(insight['status'], 'context')
        self.assertNotIn('flood', insight['title'].lower())

    def test_missing_and_nonfinite_data_emit_no_observation(self):
        for rain in [None, float('nan'), float('inf')]:
            self.assertEqual(agricultural_insights(self.fixture(rain, 20), 'plot'), [])
