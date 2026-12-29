import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from zipfile import ZipFile

from pipelines import melodi
from pipelines.statistics import unemployment


def response(body, status=200, span=None):
    stream = BytesIO(body)
    stream.status = status
    stream.headers = {"Content-Range": span}
    return stream


@patch("pipelines.melodi.time.sleep")
class ClientTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.path = self.folder / "catalog.json"
        self.client = melodi.Client()
        self.client.opener = Mock()
        self.open = self.client.opener.open

    def test_stop(self, sleep):
        for status in (403, 429, 404):
            self.open.reset_mock()
            self.open.side_effect = HTTPError(melodi.ROOT, status, "error", {}, None)
            with self.assertRaises(HTTPError):
                self.client.fetch(melodi.CATALOG, self.path, melodi.catalog)
            self.open.assert_called_once()

    def test_external_host(self, sleep):
        with self.assertRaises(ValueError):
            self.client.fetch("https://example.org/data", self.path, melodi.catalog)
        self.open.assert_not_called()

    def test_validate_before_replace(self, sleep):
        self.open.side_effect = [response(b"bad"), response(b'[{"identifier":"DS_X"}]')]
        self.path.write_bytes(b"previous")
        with self.assertRaises(ValueError):
            self.client.fetch(melodi.CATALOG, self.path, melodi.catalog)
        self.assertEqual(self.path.read_bytes(), b"previous")
        self.assertIn("DS_X", self.client.fetch(melodi.CATALOG, self.path, melodi.catalog))
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        self.assertEqual(sleep.call_count, 2)
        self.assertTrue(all(args[0][0] >= 1 for args in sleep.call_args_list))

    def test_range(self, sleep):
        self.open.side_effect = [response(b"x", 206, "bytes 1-1/2"), response(b"x", 206, "bytes 0-0/1")]
        with self.assertRaises(ValueError):
            self.client.fetch(melodi.CATALOG, self.path, Path.read_bytes, 1)
        self.assertEqual(self.client.fetch(melodi.CATALOG, self.path, Path.read_bytes, 1), b"x")

    def test_revisions(self, sleep):
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("DS_X_data.csv", "sample")
            archive.writestr("DS_X_metadata.csv", "meta")
        raw = buf.getvalue()
        item = dict(format="CSV", language="FR", id="DS_X_2023_CSV_FR", modified="1",
                    accessURL=melodi.ROOT+"file/DS_X/DS_X_2023_CSV_FR", byteSize=len(raw))
        def catalog(version):
            return response(json.dumps([dict(identifier="DS_X", product=[item], modified=version)]).encode())
        self.open.side_effect = [catalog("1"), response(raw), catalog("1"), catalog("2"), response(raw)]
        with patch.object(melodi, "Client", return_value=self.client):
            for count in (2, 3, 5):
                _, files, current = melodi.refresh(self.folder, offline=False)
                self.assertEqual(self.open.call_count, count)
                (self.folder / "manifest.json").write_text(json.dumps(current))
            files["DS_X"].write_bytes(b"bad")
            with self.assertRaises(ValueError):
                melodi.refresh(self.folder, offline=True)
            self.assertEqual(self.open.call_count, 5)

    def test_unemployment(self, sleep):
        self.path.write_text("""<Data><Series AGE="00-" SEXE="0" REF_AREA="D75"
           FREQ="A" UNIT_MEASURE="POURCENT" UNIT_MULT="0" INDICATEUR="TAUX_CHOMAGE_LOCALISE_MOYENNE_ANNUELLE">
           <Obs TIME_PERIOD="2025" OBS_VALUE="0" OBS_STATUS="A"/></Series></Data>""")
        self.assertEqual(unemployment(self.path), [("75", 2025, 0)])

    def test_temporary_error(self, sleep):
        self.open.side_effect = [HTTPError(melodi.ROOT, 503, "temporary", {}, None),
                                 response(b'[{"identifier":"DS_X"}]')]
        self.assertIn("DS_X", self.client.fetch(melodi.CATALOG, self.path, melodi.catalog))
        self.assertEqual(self.open.call_count, 2)
