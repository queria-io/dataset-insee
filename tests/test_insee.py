import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipelines import insee


class SeriesTest(unittest.TestCase):
    def setUp(self):
        self.item = insee.Indicator("test", "rate", "割合", "%", (2023,))
        self.areas = {"codgeo": ["01", "02", "03", "04"], "ctrlCodesMD5": "order"}
        self.content = {
            "nivgeo": self.item.geography.code,
            "indic": {"c_id_indicateur": "rate", "c_lib_indicateur": "Taux", "c_unite": "%"},
            "dataset": {"c_id_dataset": "test"},
            "options": {"axisFilters": {"time_period": "2023"}, "ctrlCodesMD5": "order"},
            "distribution": {"values": [0, -9999, -99999, -999999], "eftvalth": 1,
                             "eftnath": 1, "eftssth": 1, "eftdiv0th": 1},
        }

    def validate(self, year=2023):
        return insee.validate_series(self.content, self.areas, self.item, year)

    def test_zero_is_published(self):
        self.assertEqual(self.validate()["distribution"]["values"][0], 0)

    def test_year(self):
        self.assertRaises(ValueError, self.validate, 2017)

    def test_order(self):
        self.areas["ctrlCodesMD5"] = "changed"
        self.assertRaises(ValueError, self.validate)

    def test_counts(self):
        self.content["distribution"]["eftdiv0th"] = 0
        self.assertRaises(ValueError, self.validate)

    def test_unknown_mark(self):
        self.content["distribution"]["values"][0] = -1
        self.assertRaises(ValueError, self.validate)

    @patch("pipelines.download.time.sleep")
    @patch("pipelines.download.request.build_opener")
    def test_failed_refresh_keeps_previous_file(self, build, sleep):
        build.return_value.open.side_effect = [BytesIO(b""), BytesIO(b'{"content":{}}')]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "rate.json"
            path.write_bytes(b"previous")
            with self.assertRaises(KeyError):
                insee.checked(path, self.item.url(2023), False, lambda c: c["distribution"])
            self.assertEqual(path.read_bytes(), b"previous")
