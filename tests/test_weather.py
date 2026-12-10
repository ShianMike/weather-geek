import bz2
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from netCDF4 import Dataset


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "weather-data-toolkit" / "scripts"
CLI = SCRIPTS / "weather.py"


def command(*args):
    return subprocess.run(
        [sys.executable, "-B", CLI, *map(str, args)],
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


def goes_fixture(path):
    with Dataset(path, "w", format="NETCDF4") as ds:
        ds.title = "ABI L2 Cloud and Moisture Imagery"
        ds.dataset_name = "OR_ABI-L2-CMIPF-M6C13_G19_example.nc"
        ds.platform_ID = "G19"
        ds.time_coverage_start = "2025-06-09T18:00:21Z"
        ds.time_coverage_end = "2025-06-09T18:09:53Z"
        ds.createDimension("x", 3)
        ds.createDimension("y", 1)
        band = ds.createVariable("band_id", "i4")
        band.assignValue(13)
        for name, size in (("x", 3), ("y", 1)):
            axis = ds.createVariable(name, "i2", (name,))
            axis.units = "rad"
            axis.scale_factor = 0.0001
            axis.set_auto_maskandscale(False)
            axis[:] = [0, 3000, 200][:size]
        projection = ds.createVariable("goes_imager_projection", "i4")
        projection.setncatts(
            dict(
                grid_mapping_name="geostationary",
                sweep_angle_axis="x",
                perspective_point_height=35786023.0,
                semi_major_axis=6378137.0,
                semi_minor_axis=6356752.31414,
                latitude_of_projection_origin=0.0,
                longitude_of_projection_origin=-75.0,
            )
        )
        cmi = ds.createVariable("CMI", "i2", ("y", "x"), fill_value=-1)
        cmi.setncatts(
            dict(
                units="K",
                scale_factor=0.5,
                add_offset=250.0,
                grid_mapping="goes_imager_projection",
                standard_name="toa_brightness_temperature",
            )
        )
        cmi.set_auto_maskandscale(False)
        cmi[:] = [[100, -1, 100]]
        dqf = ds.createVariable("DQF", "i1", ("y", "x"), fill_value=-1)
        dqf.flag_values = [0, 1, 2]
        dqf.flag_meanings = "good_pixel_qf conditionally_usable_pixel_qf out_of_range_pixel_qf"
        dqf[:] = [[0, -1, 2]]


def nexrad_fixture(path, *, truncate_block=False, end_volume=True, first_gate=2125):
    """Build two Archive II Message 31 rays, including packed flags and a valid zero."""
    archive = struct.pack(">9s3sII4s", b"AR2V0006.", b"001", 25000, 12000, b"KTLX")
    messages = []
    for azimuth_number, status in ((1, 3), (2, 4 if end_volume else 1)):
        radial = struct.pack(
            ">4sIHHfBxHBBBBfBBH",
            b"KTLX", 12000 + azimuth_number, 25000, azimuth_number, 95.0, 0,
            68, 1, status, 1, 1, 0.5, 0, 0, 1,
        )
        block = struct.pack(">c3sIHhhHhBBff", b"D", b"VEL", 0, 4, first_gate, 250, 0, 0, 0, 8, 2.0, 129.0)
        radial += struct.pack(">I", len(radial) + 4) + block + bytes([114, 1, 0, 129])
        if len(radial) != 68:
            raise AssertionError("Unexpected size for the synthetic Message 31 ray")
        header = struct.pack(">HBBHHIHH", (len(radial) + 16) // 2, 0, 31, azimuth_number, 25000, 12000, 1, 1)
        messages.append(bytes(12) + header + radial)
    packed = bz2.compress(b"".join(messages))
    case = archive + struct.pack(">i", -len(packed)) + packed
    path.write_bytes(case[:-3] if truncate_block else case)


class CatalogTests(unittest.TestCase):
    def test_radar_sites_preserve_operator_label_location_and_coordinates(self):
        result = command("radar-sites", "--country", "jp", "--query", "kashiwa")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(len(data["sites"]), 1)
        site = data["sites"][0]
        self.assertEqual((site["site_id"], site["name"]), ("47695", "Tokyo"))
        self.assertAlmostEqual(site["longitude"], 139.959722, places=5)
        self.assertTrue(site["source_url"].startswith("https://www.jma.go.jp/"))
        self.assertIn("curated", data["coverage"])

    def test_products_distinguish_rendered_and_numeric_routes(self):
        result = command("products", "--country", "au", "--kind", "radar")
        self.assertEqual(result.returncode, 0, result.stderr)
        (product,) = json.loads(result.stdout)["products"]
        self.assertEqual(product["product_id"], "IDR00004")
        self.assertEqual(product["representation"], "rendered_image")

    def test_philippine_site_results_are_sourced(self):
        result = command("radar-sites", "--country", "PH")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual({x["name"] for x in data["sites"]}, {"Tagaytay", "Mactan"})
        self.assertTrue(all("/TCP-23EDITION2026.pdf" in x["source_url"] for x in data["sites"]))


class MetarTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))

    def test_recent_reports_preserve_raw_observation_time_and_empty_station(self):
        import metar

        response_body = json.dumps(
            [
                {
                    "icaoId": "RPLL", "obsTime": 1796720400,
                    "reportTime": "2026-12-08T09:01:00Z", "temp": 0,
                    "dewp": None, "wdir": "VRB", "wspd": 5, "altim": 1010,
                    "rawOb": "METAR RPLL 080900Z VRB05KT 9999 CLR 00// Q1010",
                }
            ]
        ).encode()
        with patch.object(metar, "urlopen", return_value=io.BytesIO(response_body)) as fetch:
            data = metar.fetch_metars(["rpll", "KSFO", "RPLL"], 2)
        report = data["reports"][0]
        self.assertEqual(data["stations_without_reports"], ["KSFO"])
        self.assertEqual(report["observed_at_utc"], "2026-12-08T09:00:00Z")
        self.assertEqual(report["air_temperature_c"], 0)
        self.assertIsNone(report["dew_point_c"])
        self.assertEqual(report["wind_direction_deg_true"], "VRB")
        self.assertIn("METAR RPLL", report["raw_report"])
        request = fetch.call_args.args[0]
        self.assertIn("ids=RPLL%2CKSFO", request.full_url)
        self.assertTrue(request.get_header("User-agent").startswith("WeatherDataToolkit/"))

    def test_http_204_means_no_recent_observation(self):
        import metar

        response = io.BytesIO(b"")
        response.status = 204
        with patch.object(metar, "urlopen", return_value=response):
            data = metar.fetch_metars(["RPLL"], 1)
        self.assertEqual(data["reports"], [])
        self.assertEqual(data["stations_without_reports"], ["RPLL"])

    def test_invalid_station_rejected_by_cli(self):
        result = command("metar", "RPLL!", "--hours", 2)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ICAO", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_malformed_response_is_distinct_from_no_reports(self):
        import metar

        with patch.object(metar, "urlopen", return_value=io.BytesIO(b'{"error":"bad"}')):
            with self.assertRaisesRegex(ValueError, "response"):
                metar.fetch_metars(["RPLL"], 1)


class LocalReaderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def read(self, *args):
        result = command(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_goes_calibration_location_and_flags(self):
        path = self.root / "cmi.nc"
        goes_fixture(path)
        good = self.read("goes-pixel", path, "--row", 0, "--column", 0)
        self.assertEqual(good["status"], "valid")
        self.assertEqual((good["value"], good["units"], good["quality_code"]), (300.0, "K", 0))
        self.assertAlmostEqual(good["longitude"], -75.0, places=5)
        self.assertAlmostEqual(good["latitude"], 0.0, places=5)
        off_earth = self.read("goes-pixel", path, "--row", 0, "--column", 1)
        self.assertEqual(off_earth["status"], "off_earth")
        self.assertIsNone(off_earth["value"])
        self.assertIsNone(off_earth["longitude"])
        invalid = self.read("goes-pixel", path, "--row", 0, "--column", 2)
        self.assertEqual(invalid["status"], "invalid_quality")
        self.assertIsNone(invalid["value"])
        self.assertEqual(invalid["quality_code"], 2)
        self.assertIsNotNone(invalid["longitude"])

    def test_goes_rejects_out_of_bounds_sample(self):
        path = self.root / "cmi.nc"
        goes_fixture(path)
        result = command("goes-pixel", path, "--row", 0, "--column", 3)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("column", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_goes_requires_file_declared_ellipsoid(self):
        path = self.root / "cmi.nc"
        goes_fixture(path)
        with Dataset(path, "a") as ds:
            ds["goes_imager_projection"].delncattr("semi_major_axis")
        result = command("goes-pixel", path, "--row", 0, "--column", 0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("metadata", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_nexrad_preserves_packed_flags_and_gate_geometry(self):
        path = self.root / "archive"
        nexrad_fixture(path)
        by_gate = [
            self.read("nexrad-gate", path, "--sweep", 0, "--ray", 0, "--moment", "VEL", "--gate", number)
            for number in range(4)
        ]
        self.assertEqual([x["value"] for x in by_gate], [-7.5, None, None, 0.0])
        self.assertEqual(
            [x["status"] for x in by_gate], ["valid", "range_folded", "below_threshold", "valid"]
        )
        self.assertEqual([x["slant_range_m"] for x in by_gate], [2125, 2375, 2625, 2875])
        self.assertEqual(by_gate[0]["station_id"], "KTLX")
        self.assertEqual(by_gate[0]["azimuth_deg"], 95.0)

    def test_nexrad_rejects_partial_archive_and_out_of_bounds_gate(self):
        path = self.root / "archive"
        for flags in (dict(truncate_block=True), dict(end_volume=False), {}):
            with self.subTest(flags=flags):
                nexrad_fixture(path, **flags)
                result = command("nexrad-gate", path, "--sweep", 0, "--ray", 0, "--moment", "VEL", "--gate", 4)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)
                if flags:
                    self.assertRegex(result.stderr, "incomplete|truncated")
                else:
                    self.assertIn("gate", result.stderr)

    def test_nexrad_preserves_signed_first_gate(self):
        path = self.root / "archive"
        nexrad_fixture(path, first_gate=-125)
        gate = self.read("nexrad-gate", path, "--sweep", 0, "--ray", 0, "--moment", "VEL", "--gate", 1)
        self.assertEqual(gate["first_gate_m"], -125)
        self.assertEqual(gate["slant_range_m"], 125)

    def test_help_lists_decoder_without_importing_it(self):
        result = command("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nexrad-gate", result.stdout)


if __name__ == "__main__":
    unittest.main()
