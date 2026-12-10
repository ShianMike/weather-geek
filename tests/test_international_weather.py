import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from netCDF4 import Dataset


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "weather-data-toolkit" / "scripts"


def cli(*args):
    return subprocess.run(
        [sys.executable, "-B", SCRIPTS / "weather.py", *map(str, args)],
        text=True,
        capture_output=True,
        timeout=25,
        check=False,
    )


def station_feature(name, identifier, longitude=121.04444444, latitude=14.64666667):
    return {
        "type": "Feature",
        "id": identifier,
        "geometry": {"type": "Point", "coordinates": [longitude, latitude, 42]},
        "properties": {
            "name": name,
            "wigos_station_identifier": identifier,
            "traditional_station_identifier": identifier.rsplit("-", 1)[-1],
            "facility_type": "landFixed",
            "territory_name": "PHL",
            "barometer_height": 46,
            "topics": ["origin/a/wis2/ph-pagasa/data/core/weather/surface-based-observations/synop"],
            "status": "operational",
        },
    }


def write_rw(path, *, end="093000", quantity="ACRR"):
    with Dataset(path, "w") as ds:
        ds.Conventions = "ODIM_H5/V2_3"
        ds.createGroup("what").setncatts(
            {"object": "COMP", "date": "20261208", "time": end, "source": "ORG:78,CMT:Test DWD"}
        )
        ds.createGroup("where").setncatts(
            {
                "projdef": "EPSG:3857",
                "xsize": 2, "ysize": 2, "xscale": 1000.0, "yscale": 1000.0,
                "UL_lat": 0.01796630538796, "UL_lon": 0.0,
                "UR_lat": 0.01796630538796, "UR_lon": 0.01796630568239,
                "LL_lat": 0.0, "LL_lon": 0.0, "LR_lat": 0.0, "LR_lon": 0.01796630568239,
            }
        )
        grid = ds.createGroup("dataset1")
        grid.createGroup("what").setncatts(
            {
                "product": "COMP", "prodname": "RW",
                "startdate": "20261208", "starttime": "083000",
                "enddate": "20261208", "endtime": end,
            }
        )
        field = grid.createGroup("data1")
        field.createGroup("what").setncatts(
            {"quantity": quantity, "gain": 0.1, "offset": -0.1, "nodata": 65535, "undetect": 0}
        )
        field.createDimension("rows", 2)
        field.createDimension("columns", 2)
        field.createVariable("data", "u2", ("rows", "columns"))[:] = [[12, 65535], [0, 1]]


class InternationalTest(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def read_cli(self, *args):
        result = cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_radar_proximity_filters_by_distance_and_preserves_sources(self):
        payload = self.read_cli("radar-sites", "--country", "PH", "--near", 10.32, 123.98, "--within-km", 10)
        site, = payload["sites"]
        self.assertEqual(site["name"], "Mactan")
        self.assertAlmostEqual(site["distance_km"], 0.304, places=2)
        self.assertTrue(site["source_url"].startswith("https://"))
        german = self.read_cli("radar-sites", "--country", "DE", "--near", 52.52, 13.405, "--within-km", 100)
        self.assertEqual(german["sites"][0]["site_id"], "PRO")
        self.assertTrue(all(site["distance_km"] <= 100 for site in german["sites"]))

    def test_radar_proximity_rejects_non_finite_coordinates_and_unscoped_radius(self):
        for args in (("--near", "nan", 0), ("--within-km", 10)):
            result = cli("radar-sites", *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)

    def test_pagasa_search_finishes_pagination_and_preserves_identifiers(self):
        import pagasa

        first = station_feature("APARRI COMPLEX", "0-20000-0-98232")
        second = station_feature("SCIENCE GARDEN", "0-20000-0-98430")
        pages = [
            {"type": "FeatureCollection", "numberMatched": 2, "features": [first], "links": [{"rel": "next"}]},
            {"type": "FeatureCollection", "numberMatched": 2, "features": [second], "links": []},
        ]
        with patch.object(pagasa, "get_bytes", side_effect=[json.dumps(page).encode() for page in pages]) as fetch:
            output = pagasa.find_stations(query="Science Garden")
        station, = output["stations"]
        self.assertEqual(station["wigos_id"], "0-20000-0-98430")
        self.assertEqual(station["traditional_id"], "98430")
        self.assertEqual((station["longitude"], station["latitude"]), (121.04444444, 14.64666667))
        self.assertEqual((station["reported_elevation_m"], station["barometer_height_m"]), (42, 46))
        self.assertIn("offset=1", fetch.call_args.args[0])

    def test_pagasa_does_not_pass_a_partial_snapshot_off_as_a_complete_search(self):
        import pagasa

        page = {"type": "FeatureCollection", "numberMatched": 2, "features": [
            station_feature("APARRI COMPLEX", "0-20000-0-98232")
        ], "links": []}
        with patch.object(pagasa, "get_bytes", return_value=json.dumps(page).encode()):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                pagasa.find_stations(query="Science Garden")

    def test_pagasa_exact_lookup_keeps_live_station_metadata(self):
        import pagasa

        payload = station_feature("SCIENCE GARDEN", "0-20000-0-98430")
        with patch.object(pagasa, "get_bytes", return_value=json.dumps(payload).encode()) as fetch:
            fieldbook = pagasa.find_stations(wigos_id="0-20000-0-98430")
        self.assertEqual(fieldbook["stations"][0]["status"], "operational")
        self.assertTrue(fetch.call_args.args[0].endswith("/0-20000-0-98430?f=json"))

    def test_radolan_uses_north_up_projection_and_preserves_missing_codes(self):
        path = self.root / "rw.hdf5"
        write_rw(path)
        north = self.read_cli("radolan-pixel", path, "--point", 0.01347, 0.00449)
        self.assertEqual((north["row"], north["column"]), (0, 0))
        self.assertAlmostEqual(north["depth_mm"], 1.1)
        self.assertEqual(north["accumulation_start_utc"], "2026-12-08T08:30:00Z")
        self.assertEqual(north["accumulation_end_utc"], "2026-12-08T09:30:00Z")
        for row, col, status, value in ((0, 1, "no_data", None), (1, 0, "below_detection", None), (1, 1, "valid", 0.0)):
            output = self.read_cli("radolan-pixel", path, "--cell", row, col)
            self.assertEqual((output["status"], output["depth_mm"]), (status, value))
        outside = self.read_cli("radolan-pixel", path, "--point", 0.03, 0.00449)
        self.assertEqual(outside["status"], "outside_grid")
        self.assertIsNone(outside["depth_mm"])

    def test_radolan_fetch_resolves_exact_object_and_never_overwrites(self):
        import dwd

        source = self.root / "source.hdf5"
        landed = self.root / "landed.hdf5"
        write_rw(source)
        listing = b'''<a href="raa01-rw_10000-2612080930-dwd---bin.hdf5">one</a>
        <a href="raa01-rw_10000-latest-dwd---bin.hdf5">latest</a>
        <a href="raa01-rw_10000-2612080920-dwd---bin.hdf5">older</a>'''
        with patch.object(dwd, "get_bytes", side_effect=[listing, source.read_bytes()]) as fetch:
            receipt = dwd.fetch_rw(landed)
        self.assertTrue(receipt["source_url"].endswith("raa01-rw_10000-2612080930-dwd---bin.hdf5"))
        self.assertEqual(receipt["accumulation_end_utc"], "2026-12-08T09:30:00Z")
        self.assertEqual(len(receipt["sha256"]), 64)
        self.assertEqual(landed.read_bytes(), source.read_bytes())
        self.assertEqual(fetch.call_count, 2)
        with patch.object(dwd, "get_bytes") as skipped:
            with self.assertRaises(FileExistsError):
                dwd.fetch_rw(landed)
            skipped.assert_not_called()

    def test_radolan_fetch_rejects_bad_product_or_timestamp_without_leaving_files(self):
        import dwd

        source = self.root / "source.hdf5"
        landed = self.root / "landed.hdf5"
        for quantity, at in (("RATE", "2026-12-08T09:30Z"), ("ACRR", "2026-12-08T09:40Z")):
            write_rw(source, quantity=quantity)
            with self.subTest(quantity=quantity, at=at), patch.object(dwd, "get_bytes", return_value=source.read_bytes()):
                with self.assertRaisesRegex(ValueError, "ACRR|time"):
                    dwd.fetch_rw(landed, at=at)
                self.assertEqual(list(self.root.iterdir()), [source])

    def test_expired_operational_object_resolves_exact_daily_archive_member(self):
        import dwd

        source = self.root / "source.hdf5"
        landed = self.root / "landed.hdf5"
        write_rw(source)
        payload = source.read_bytes()
        filename = "raa01-rw_10000-2612080930-dwd---bin.hdf5"
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode="w:gz") as archive:
            unrelated = tarfile.TarInfo("../do-not-extract")
            unrelated.size = 3
            archive.addfile(unrelated, io.BytesIO(b"bad"))
            member = tarfile.TarInfo(filename)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
        with patch.object(dwd, "get_bytes", side_effect=[dwd.ResourceNotFound("expired"), tar_buffer.getvalue()]):
            receipt = dwd.fetch_rw(landed, at="2026-12-08T09:30Z")
        self.assertTrue(receipt["source_url"].endswith("/RW-hdf5-261208.tar.gz"))
        self.assertEqual(receipt["archive_member"], filename)
        self.assertEqual(landed.read_bytes(), payload)
        self.assertEqual(set(self.root.iterdir()), {source, landed})


if __name__ == "__main__":
    unittest.main()
