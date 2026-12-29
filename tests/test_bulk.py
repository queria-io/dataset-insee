import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import duckdb

from pipelines import bulk, melodi


class BulkTest(unittest.TestCase):
    def test_discovery(self):
        item = {"id": "DS_NEW_CSV_FR", "language": "FR", "format": "CSV",
                "accessURL": melodi.ROOT + "file/DS_NEW/DS_NEW_CSV_FR"}
        rows = {"DS_NEW": {"identifier": "DS_NEW", "product": [item], "numObservations": 3},
                "DS_OLD": {"identifier": "DS_OLD", "numObservations": 0}}
        self.assertEqual(melodi.available(rows), ["DS_NEW"])
        rows["DS_OLD"]["numObservations"] = 1
        with self.assertRaises(ValueError):
            melodi.available(rows)

    def test_all_rows(self):
        with tempfile.TemporaryDirectory() as directory, duckdb.connect() as db:
            stage = Path(directory)
            archive = stage / "DS_X.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("DS_X_data.csv", "GEO;OBS_VALUE;OBS_STATUS\n001;0.00;A\n002;;M\n")
                z.writestr("DS_X_metadata.csv", 'COD_VAR;LIB_VAR;COD_MOD;LIB_MOD\nGEO;Zone;001;"A;B";\n')
            cols, labels, n = bulk.convert(db, "DS_X", archive, 2, stage)
            self.assertEqual(cols, ["geo", "obs_value", "obs_status"])
            self.assertEqual(labels, {"geo": "Zone"})
            self.assertEqual(db.read_parquet(str(stage / "DS_X.parquet")).fetchall(),
                             [("001", "0.00", "A"), ("002", None, "M")])
            self.assertEqual(db.read_parquet(str(stage / "DS_X.labels.parquet")).fetchall(),
                             [("DS_X", "GEO", "Zone", "001", "A;B", None)])
            self.assertEqual(n, 2)
            self.assertEqual(bulk.convert(db, "DS_X", archive, 3, stage)[2], 2)
