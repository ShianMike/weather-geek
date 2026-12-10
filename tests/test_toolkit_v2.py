"""Deterministic tests for weather-data-toolkit v2 expansion.

Covers the expanded catalog (catalog_v2.json merged via CLI while keeping
catalog.json intact), grib-idx, odim-inspect (lazy backend), recon-parse,
synop-parse, gnss-pwv, and documentation link hygiene.
"""

import gzip
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "weather-data-toolkit" / "scripts"
REFERENCES = SCRIPTS.parent / "references"
CATALOG = REFERENCES / "catalog.json"
CATALOG_V2 = REFERENCES / "catalog_v2.json"

HAS_NETCDF4 = importlib.util.find_spec("netCDF4") is not None
HAS_H5PY = importlib.util.find_spec("h5py") is not None

NEW_COUNTRIES = {"DK", "NL", "GB", "FR", "IT", "ES", "AT", "HU", "KR", "TW", "IN", "BR", "AR", "MX", "NZ"}
REQUIRED_SITE_KEYS = {
    "countries",
    "operator",
    "site_id",
    "wmo_id",
    "name",
    "location",
    "latitude",
    "longitude",
    "antenna_elevation_m",
    "vertical_reference",
    "source_inventory_date",
    "source_url",
}


def run_cli(*argv):
    """Run weather.main() in-process and return (exit_code, stdout, stderr)."""
    import weather

    out, err = io.StringIO(), io.StringIO()
    code = 0
    full_argv = ["weather.py", *map(str, argv)]
    with patch.object(sys, "argv", full_argv), redirect_stdout(out), redirect_stderr(err):
        try:
            weather.main()
        except SystemExit as exc:
            code = exc.code or 0
    return code, out.getvalue(), err.getvalue()


def run_subprocess(*argv):
    """Run weather.py in a fresh Python subprocess."""
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / "weather.py"), *map(str, argv)],
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


class ToolkitV2TestCase(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli_json(self, *argv):
        code, out, err = run_cli(*argv)
        self.assertEqual(code, 0, err)
        return json.loads(out)


class ExpandedCatalogTests(ToolkitV2TestCase):
    def test_base_catalog_remains_intact_and_merged_catalog_meets_expansion_targets(self):
        base = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.assertEqual(len(base["sites"]), 63)
        self.assertEqual(len(base["products"]), 37)

        v2 = json.loads(CATALOG_V2.read_text(encoding="utf-8"))
        for site in v2["sites"]:
            self.assertTrue(REQUIRED_SITE_KEYS.issubset(site.keys()), site.get("site_id"))
            self.assertTrue(-90 <= site["latitude"] <= 90, site["site_id"])
            self.assertTrue(-180 <= site["longitude"] <= 180, site["site_id"])
            self.assertIsInstance(site["antenna_elevation_m"], (int, float), site["site_id"])
            self.assertTrue(site["source_url"].startswith("https://"), site["site_id"])

        all_sites_payload = self.cli_json("radar-sites")
        sites = all_sites_payload["sites"]
        self.assertGreaterEqual(len(sites), 95)
        countries = {cc for site in sites for cc in site["countries"]}
        self.assertGreaterEqual(len(countries), 26)
        self.assertTrue(NEW_COUNTRIES.issubset(countries))

        # Unique site IDs across merged catalog
        site_ids = [site["site_id"] for site in sites]
        self.assertEqual(len(site_ids), len(set(site_ids)))

    def test_berlin_pro_constraint_still_holds_across_merged_catalog(self):
        payload = self.cli_json("radar-sites", "--near", 52.52, 13.405)
        self.assertEqual(payload["sites"][0]["site_id"], "PRO")
        self.assertLess(payload["sites"][0]["distance_km"], 100)

        for cc in ("DK", "NL", "AT", "KR", "TW", "IN", "BR", "AR", "MX", "NZ"):
            filtered = self.cli_json("radar-sites", "--country", cc)
            self.assertGreaterEqual(len(filtered["sites"]), 2, cc)

    def test_expanded_products_are_queryable_and_kinds_match_cli(self):
        import weather

        products_payload = self.cli_json("products")
        products = products_payload["products"]
        self.assertGreaterEqual(len(products), 51)
        product_ids = {p["product_id"] for p in products}
        for expected in (
            "AIGEFS",
            "HGEFS",
            "NHC Aircraft Reconnaissance",
            "GK-2A AMI",
            "WIS2 Global Discovery and SYNOP BUFR4",
            "Sentinel-1 SAR",
            "SWOT",
            "ARM Datastreams",
            "SPC SFCOA",
            "UNR IGS20 GNSS Troposphere",
        ):
            self.assertIn(expected, product_ids)
        catalog_kinds = tuple(sorted({p["kind"] for p in products}))
        self.assertEqual(weather.product_kinds(), catalog_kinds)


class GribIdxTests(ToolkitV2TestCase):
    WG2_FIXTURE = "\n".join(
        [
            "1:0:d=2026120800:PRMSL:mean sea level:anl:",
            "2:869669:d=2026120800:TMP:2 m above ground:anl:",
            "3:1376621:d=2026120800:HGT:500 mb:anl:",
            "4.1:2210746:d=2026120800:UGRD:10 m above ground:6 hour fcst:",
            "4.2:2210746:d=2026120800:VGRD:10 m above ground:6 hour fcst:",
            "5:3100000:d=2026120800:APCP:surface:0-6 hour acc fcst:",
        ]
    )

    ECMWF_FIXTURE = "\n".join(
        [
            '{"domain":"g","date":"20261208","time":"0000","step":"0","levtype":"sfc","param":"2t","_offset":0,"_length":315462}',
            '{"domain":"g","date":"20261208","time":"0000","step":"6","levtype":"pl","levelist":"500","param":"gh","_offset":315462,"_length":512000}',
            '{"domain":"g","date":"20261208","time":"0000","step":"6","levtype":"sfc","param":"tp","_offset":827462}',
        ]
    )

    def test_wgrib2_idx_handles_submessages_and_open_ended_final_record(self):
        idx_path = self.root / "gfs.idx"
        idx_path.write_text(self.WG2_FIXTURE, encoding="utf-8")

        all_recs = self.cli_json("grib-idx", "--file", idx_path)
        self.assertEqual(all_recs["format"], "wgrib2_idx")
        self.assertEqual(all_recs["total_records"], 6)
        r1, r2, r3, r41, r42, r5 = all_recs["records"]
        self.assertEqual(r1["range_header"], "bytes=0-869668")
        self.assertEqual(r1["byte_length"], 869669)
        self.assertEqual(r41["range_header"], "bytes=2210746-3099999")
        self.assertEqual(r42["range_header"], "bytes=2210746-3099999")
        self.assertEqual(r5["range_header"], "bytes=3100000-")
        self.assertIsNone(r5["end_byte"])

        filtered = self.cli_json(
            "grib-idx", "--file", idx_path, "--var", "ugrd", "--level", "10 m", "--pattern", "6 hour fcst"
        )
        self.assertEqual(filtered["matched_count"], 1)
        self.assertEqual(filtered["records"][0]["variable"], "UGRD")
        self.assertEqual(filtered["records"][0]["range_header"], "bytes=2210746-3099999")

    def test_ecmwf_jsonlines_and_remote_url_mode(self):
        import grib_idx

        idx_path = self.root / "ifs.index"
        idx_path.write_text(self.ECMWF_FIXTURE, encoding="utf-8")
        res = self.cli_json("grib-idx", "--file", idx_path, "--level", "500 pl")
        self.assertEqual(res["format"], "ecmwf_jsonlines")
        self.assertEqual(res["matched_count"], 1)
        self.assertEqual(res["records"][0]["variable"], "gh")
        self.assertEqual(res["records"][0]["range_header"], "bytes=315462-827461")

        full = self.cli_json("grib-idx", "--file", idx_path)
        self.assertEqual(full["records"][-1]["range_header"], "bytes=827462-")

        url = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.t00z.sfc.f006.grib2.idx"
        with patch.object(grib_idx, "get_bytes", return_value=self.WG2_FIXTURE.encode("utf-8")) as mock_get:
            remote = grib_idx.fetch_index_url(url, var="TMP")
        self.assertEqual(remote["source_url"], url)
        self.assertEqual(remote["matched_count"], 1)
        self.assertEqual(remote["records"][0]["range_header"], "bytes=869669-1376620")
        mock_get.assert_called_once()

    def test_grib_idx_rejects_invalid_inputs_without_tracebacks(self):
        idx_path = self.root / "gfs.idx"
        idx_path.write_text(self.WG2_FIXTURE, encoding="utf-8")
        bad_path = self.root / "bad.idx"
        bad_path.write_text("not:valid\n", encoding="utf-8")

        for argv in (
            ("grib-idx", "--file", self.root / "missing.idx"),
            ("grib-idx", "--file", bad_path),
            ("grib-idx", "--file", idx_path, "--pattern", "[unclosed"),
            ("grib-idx", "--url", "ftp://example.com/a.idx"),
        ):
            with self.subTest(argv=argv):
                code, _, err = run_cli(*argv)
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", err)


class OdimInspectTests(ToolkitV2TestCase):
    def _write_pvol(self, path, *, version="ODIM_H5/V2_3", rstart=0.0):
        from netCDF4 import Dataset

        with Dataset(path, "w", format="NETCDF4") as ds:
            ds.Conventions = version
            ds.createGroup("what").setncatts(
                {"object": "PVOL", "date": "20261208", "time": "000000", "source": "NOD:fianj"}
            )
            ds.createGroup("where").setncatts({"lat": 60.9039, "lon": 27.1081, "height": 139.0})

            # Dataset 1 (lowest elevation, two quantities)
            d1 = ds.createGroup("dataset1")
            d1.createGroup("what").setncatts(
                {"product": "SCAN", "startdate": "20261208", "starttime": "000000"}
            )
            d1.createGroup("where").setncatts(
                {"elangle": 0.3, "nbins": 4, "nrays": 3, "rstart": rstart, "rscale": 500.0}
            )
            q1 = d1.createGroup("data1")
            q1.createGroup("what").setncatts(
                {"quantity": "DBZH", "gain": 0.5, "offset": -32.0, "nodata": 255, "undetect": 0}
            )
            q1.createDimension("rays", 3)
            q1.createDimension("bins", 4)
            v1 = q1.createVariable("data", "u1", ("rays", "bins"))
            v1.set_auto_maskandscale(False)
            # (0,0)=valid 0.0 dBZ (raw 64), (0,1)=undetect (0), (0,2)=nodata (255), (1,0)=valid 36.5 dBZ (137)
            v1[:] = [[64, 0, 255, 80], [137, 0, 0, 255], [0, 0, 255, 255]]

            q2 = d1.createGroup("data2")
            q2.createGroup("what").setncatts(
                {"quantity": "VRADH", "gain": 0.25, "offset": -31.75, "nodata": 255, "undetect": 0}
            )
            q2.createDimension("rays", 3)
            q2.createDimension("bins", 4)
            v2 = q2.createVariable("data", "u1", ("rays", "bins"))
            v2.set_auto_maskandscale(False)
            v2[:] = [[167, 0, 255, 100], [127, 0, 0, 255], [0, 0, 255, 255]]

            # Dataset 2 (higher elevation)
            d2 = ds.createGroup("dataset2")
            d2.createGroup("where").setncatts(
                {"elangle": 1.5, "nbins": 4, "nrays": 3, "rstart": rstart, "rscale": 250.0}
            )
            d2q1 = d2.createGroup("data1")
            d2q1.createGroup("what").setncatts(
                {"quantity": "DBZH", "gain": 0.5, "offset": -32.0, "nodata": 255, "undetect": 0}
            )
            d2q1.createDimension("rays", 3)
            d2q1.createDimension("bins", 4)
            d2v1 = d2q1.createVariable("data", "u1", ("rays", "bins"))
            d2v1.set_auto_maskandscale(False)
            d2v1[:] = [[100, 0, 255, 64], [0, 0, 0, 0], [0, 0, 0, 0]]

    def _write_comp(self, path, *, wrap_nodata=False, nan_flags=False):
        from netCDF4 import Dataset

        with Dataset(path, "w", format="NETCDF4") as ds:
            ds.Conventions = "ODIM_H5/V2_3"
            root_what = {
                "object": "COMP",
                "date": "20261208",
                "time": "093000",
                "source": "ORG:78",
                # Root-inherited encoding (like DMI/COMP variants)
                "gain": 0.1,
                "offset": 0.0,
                "nodata": 65535 if not wrap_nodata else -1.0,
                "undetect": 0,
            }
            if nan_flags:
                root_what["nodata"] = float("nan")
                root_what["undetect"] = float("inf")
            ds.createGroup("what").setncatts(root_what)
            ds.createGroup("where").setncatts({"projdef": "EPSG:3857", "xsize": 2, "ysize": 2})
            d1 = ds.createGroup("dataset1")
            d1.createGroup("what").setncatts({"product": "COMP", "quantity": "ACRR"})
            q1 = d1.createGroup("data1")
            q1.createGroup("what").setncatts({"quantity": "ACRR"})
            q1.createDimension("rows", 2)
            q1.createDimension("columns", 2)
            if nan_flags:
                var = q1.createVariable("data", "f4", ("rows", "columns"))
                var.set_auto_maskandscale(False)
                var[:] = [[2.5, float("nan")], [float("inf"), 0.0]]
            elif wrap_nodata:
                var = q1.createVariable("data", "u1", ("rows", "columns"))
                var.set_auto_maskandscale(False)
                var[:] = [[12, 255], [0, 5]]
            else:
                var = q1.createVariable("data", "u2", ("rows", "columns"))
                var.set_auto_maskandscale(False)
                var[:] = [[15, 65535], [0, 10]]

    @unittest.skipUnless(HAS_NETCDF4, "requires netCDF4 to synthesize HDF5 test fixtures")
    def test_pvol_inspection_and_sampling_with_flags_and_geometry(self):
        path = self.root / "pvol_23.h5"
        self._write_pvol(path, version="ODIM_H5/V2_3", rstart=0.5)

        meta = self.cli_json("odim-inspect", path)
        self.assertEqual(meta["object"], "PVOL")
        self.assertEqual(meta["odim_version"], "2.3")
        self.assertEqual(meta["dataset_count"], 2)
        self.assertEqual([d["name"] for d in meta["datasets"]], ["dataset1", "dataset2"])
        self.assertAlmostEqual(meta["datasets"][0]["elangle_deg"], 0.3, places=3)
        self.assertAlmostEqual(meta["datasets"][1]["elangle_deg"], 1.5, places=3)
        self.assertEqual([q["quantity"] for q in meta["datasets"][0]["quantities"]], ["DBZH", "VRADH"])

        # Valid 0.0 dBZ (must preserve valid zero), undetect, nodata, and VRADH on dataset1
        valid_zero = self.cli_json("odim-inspect", path, "--dataset", "dataset1", "--quantity", "DBZH", "--row", 0, "--col", 0)
        self.assertEqual(valid_zero["sample"]["status"], "valid")
        self.assertEqual(valid_zero["sample"]["value"], 0.0)
        self.assertAlmostEqual(valid_zero["sample"]["slant_range_m"], 750.0, places=3)

        undetect = self.cli_json("odim-inspect", path, "--dataset", "1", "--quantity", "dbzh", "--row", 0, "--col", 1)
        self.assertEqual(undetect["sample"]["status"], "undetect")
        self.assertIsNone(undetect["sample"]["value"])

        nodata = self.cli_json("odim-inspect", path, "--dataset", "dataset1", "--quantity", "DBZH", "--row", 0, "--col", 2)
        self.assertEqual(nodata["sample"]["status"], "nodata")
        self.assertIsNone(nodata["sample"]["value"])

        vradh = self.cli_json("odim-inspect", path, "--dataset", "dataset1", "--quantity", "VRADH", "--row", 0, "--col", 0)
        self.assertEqual(vradh["sample"]["status"], "valid")
        self.assertAlmostEqual(vradh["sample"]["value"], 10.0, places=4)

        # ODIM 2.4 uses meters for rstart
        path24 = self.root / "pvol_24.h5"
        self._write_pvol(path24, version="ODIM_H5/V2_4", rstart=500.0)
        s24 = self.cli_json("odim-inspect", path24, "--dataset", "dataset2", "--quantity", "DBZH", "--row", 0, "--col", 0)
        self.assertEqual(s24["odim_version"], "2.4")
        self.assertEqual(s24["datasets"][1]["rstart_units"], "m")
        self.assertAlmostEqual(s24["sample"]["slant_range_m"], 625.0, places=3)

    @unittest.skipUnless(HAS_NETCDF4, "requires netCDF4 to synthesize HDF5 test fixtures")
    def test_comp_root_inheritance_wrapped_nodata_and_nan_safety(self):
        comp = self.root / "comp_std.h5"
        self._write_comp(comp)
        res = self.cli_json("odim-inspect", comp, "--row", 0, "--col", 0)
        self.assertEqual(res["object"], "COMP")
        self.assertEqual(res["sample"]["status"], "valid")
        self.assertAlmostEqual(res["sample"]["value"], 1.5, places=4)

        wrapped = self.root / "comp_wrap.h5"
        self._write_comp(wrapped, wrap_nodata=True)
        w_res = self.cli_json("odim-inspect", wrapped, "--row", 0, "--col", 1)
        self.assertEqual(w_res["sample"]["status"], "nodata")

        nan_comp = self.root / "comp_nan.h5"
        self._write_comp(nan_comp, nan_flags=True)
        n_res = self.cli_json("odim-inspect", nan_comp, "--row", 0, "--col", 1)
        self.assertEqual(n_res["sample"]["status"], "nodata")
        u_res = self.cli_json("odim-inspect", nan_comp, "--row", 1, "--col", 0)
        self.assertEqual(u_res["sample"]["status"], "undetect")

    def test_lazy_imports_and_error_handling(self):
        # Verify --help and importing odim work even when both netCDF4 and h5py are unavailable
        probe = (
            "import sys, runpy; "
            "sys.modules['netCDF4']=None; sys.modules['h5py']=None; "
            "import odim; "
            "sys.argv=['weather.py', '--help']; "
            "runpy.run_path(sys.argv_path if hasattr(sys, 'argv_path') else r'" + str(SCRIPTS / "weather.py") + "', run_name='__main__')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", probe],
            cwd=str(SCRIPTS),
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("odim-inspect", proc.stdout)

        bad_file = self.root / "not_hdf5.h5"
        bad_file.write_text("not hdf5", encoding="utf-8")
        code, _, err = run_cli("odim-inspect", bad_file)
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

        if HAS_NETCDF4:
            pvol = self.root / "pvol.h5"
            self._write_pvol(pvol)
            for argv in (
                ("odim-inspect", pvol, "--row", 0),
                ("odim-inspect", pvol, "--dataset", "dataset9"),
                ("odim-inspect", pvol, "--quantity", "ZDR"),
                ("odim-inspect", pvol, "--dataset", "dataset1", "--quantity", "DBZH", "--row", 99, "--col", 0),
            ):
                with self.subTest(argv=argv):
                    c, _, e = run_cli(*argv)
                    self.assertNotEqual(c, 0)
                    self.assertNotIn("Traceback", e)


class ReconParseTests(ToolkitV2TestCase):
    HDOB_FIXTURE = "\n".join(
        [
            "URNT15 KNHC 281430",
            "NOAA2 1218A KATRINA HDOB 05 20050828",
            "142230 2612N 08752W 7010 03057 9282 +102 +102 141153 166 148 999 00",
            "235930 2615N 08755W 0004 00100 0004 +280 +260 090035 040 032 012 00",
            "000130 2620N 08800W 2000 12350 5150 -450 -520 270060 065 999 999 00",
        ]
    )

    VDM_FIXTURE = "\n".join(
        [
            "URNT12 KNHC 241120",
            "VORTEX DATA MESSAGE AL162016",
            "A. 24/11:12:50Z",
            "B. 10.97 deg N 082.77 deg W",
            "C. 700 mb 2927 m",
            "D. 977 mb",
            "E. 210 deg 11 kt",
            "F. CLOSED",
            "G. C20",
            "H. 90 kt",
            "I. 144 deg 5 nm 11:07:00Z",
            "J. 253 deg 78 kt",
            "K. 158 deg 8 nm 11:07:30Z",
            "L. 95 kt",
            "M. 314 deg 5 nm 11:17:00Z",
            "N. 033 deg 108 kt",
            "O. 349 deg 14 nm 11:17:30Z",
            "P. 10 C / 3042 m",
            "Q. 18 C / 3045 m",
            "R. NA / NA",
            "S. 12345 / 7",
            "T. 0.02 / 1 nm",
            "U. AF301 0616A OTTO OB 13",
            "MAX FL WIND 108 KT 349 / 14 NM 11:17:00Z",
        ]
    )

    RECCO_FIXTURE = "\n".join(
        [
            "URNT11 KNHC 031215",
            "97779 12104 0275N 0792W 30508 14085 10081 /0992",
            "RMK AF307 0201A ARTHUR OB 04 SWS = 28 KTS",
        ]
    )

    TEMPDROP_FIXTURE = "\n".join(
        [
            "UZNT13 KWBC 300018",
            "XXAA 80001 99972 28245 73045 00095 /////",
            "61616 NOAA2 1218A SAM OB 19",
            "62626 EYEWALL MBL WND 08639 DLM WND 12545 850-200 WL 150 07132 083 REL 2049N05789W 235953 SPL 2055N05804W 000448",
        ]
    )

    def test_hdob_decodes_slp_and_high_altitude_dvalue(self):
        res = self.cli_json("recon-parse", "--text", self.HDOB_FIXTURE)
        self.assertEqual(res["bulletin_type"], "hdob")
        self.assertEqual(res["record_count"], 3)
        r0, r1, r2 = res["records"]
        self.assertEqual(r0["timestamp_utc"], "2005-08-28T14:22:30Z")
        self.assertAlmostEqual(r0["latitude"], 26.2, places=3)
        self.assertAlmostEqual(r0["longitude"], -87.8667, places=3)
        self.assertEqual(r0["fl_pressure_hpa"], 701.0)
        self.assertEqual(r0["extrap_slp_hpa"], 928.2)
        self.assertEqual((r0["fl_wind_30s_dir_deg"], r0["fl_wind_30s_kt"]), (141, 153))
        self.assertEqual((r0["fl_wind_10s_max_kt"], r0["sfmr_wind_kt"]), (166, 148))
        self.assertIsNone(r0["sfmr_rain_mmhr"])

        # 0004 -> 1000.4 hPa rollover
        self.assertEqual(r1["fl_pressure_hpa"], 1000.4)
        self.assertEqual(r1["extrap_slp_hpa"], 1000.4)
        # Midnight rollover + G-IV above 550 hPa -> negative D-value 5150 -> -150 m
        self.assertEqual(r2["timestamp_utc"], "2005-08-29T00:01:30Z")
        self.assertEqual(r2["fl_pressure_hpa"], 200.0)
        self.assertIsNone(r2["extrap_slp_hpa"])
        self.assertEqual(r2["d_value_m"], -150)

    def test_vdm_recco_and_temp_drop_from_file_and_text(self):
        vdm_res = self.cli_json("recon-parse", "--text", self.VDM_FIXTURE)
        self.assertEqual(vdm_res["bulletin_type"], "vdm")
        self.assertEqual(vdm_res["summary"]["extrap_slp_hpa"], 977.0)
        self.assertEqual(vdm_res["summary"]["fl_wind_kt"], 108)
        self.assertEqual(vdm_res["summary"]["sfmr_wind_kt"], 95)
        self.assertEqual((vdm_res["summary"]["latitude"], vdm_res["summary"]["longitude"]), (10.97, -82.77))
        self.assertEqual(vdm_res["vdm"]["eye_shape"], "C")
        self.assertEqual(vdm_res["vdm"]["eye_diameter_nm"], 20)

        # Standard numeric RECCO tokens (5-digit octant+lat and lon+Bfc)
        recco_text = "URNT11 KNHC 031215\n97779 12104 00275 79200 30508 14085 10081 /0992\nRMK AF307 0201A ARTHUR OB 04 SWS = 28 KTS"
        recco_res = self.cli_json("recon-parse", "--text", recco_text, "--type", "recco")
        self.assertEqual(recco_res["bulletin_type"], "recco")
        self.assertEqual(recco_res["summary"]["extrap_slp_hpa"], 992.0)
        self.assertEqual(recco_res["summary"]["fl_wind_kt"], 85)
        self.assertEqual(recco_res["summary"]["sfmr_wind_kt"], 28)
        self.assertAlmostEqual(recco_res["summary"]["latitude"], 27.5, places=2)
        self.assertAlmostEqual(recco_res["summary"]["longitude"], -79.2, places=2)

        drop_path = self.root / "sam_drop.txt"
        drop_path.write_text(self.TEMPDROP_FIXTURE, encoding="utf-8")
        drop_res = self.cli_json("recon-parse", "--file", drop_path, "--type", "temp-drop")
        self.assertEqual(drop_res["bulletin_type"], "temp_drop")
        self.assertEqual(drop_res["mission"], "NOAA2 1218A SAM OB 19")
        dw = drop_res["summary"]["dropwindsonde"]
        self.assertEqual(dw["classification"], "EYEWALL")
        self.assertEqual(dw["surface_pressure_hpa"], 972.0)
        # FM 37 +500 rule: 73045 -> 230 deg / 145 kt
        self.assertEqual((dw["surface_wind"]["dir_deg"], dw["surface_wind"]["speed_kt"]), (230, 145))
        self.assertEqual((dw["mbl_wind"]["dir_deg"], dw["mbl_wind"]["speed_kt"]), (86, 39))
        self.assertEqual((dw["dlm_wind"]["dir_deg"], dw["dlm_wind"]["speed_kt"]), (125, 45))
        self.assertEqual((dw["wl150_wind"]["dir_deg"], dw["wl150_wind"]["speed_kt"]), (71, 32))
        self.assertEqual(dw["splash"]["time_utc"], "00:04:48Z")

    def test_vdm_extrap_prefix_and_temp_drop_full_section1_latlon_do_not_corrupt_slp(self):
        vdm_extrap = (
            "URNT12 KNHC 081747\n"
            "VORTEX DATA MESSAGE AL142024\n"
            "A. 08/16:53:30Z\n"
            "B. 22.47 deg N 088.29 deg W\n"
            "C. 700 mb 2453 m\n"
            "D. EXTRAP 927 mb\n"
            "H. 137 kt\n"
            "J. 013 deg 122 kt\n"
            "U. AF309 1414A MILTON OB 35\n"
            "MAX FL WIND 131 KT 267 / 20 NM 15:25:00Z\n"
        )
        vdm_parsed = self.cli_json("recon-parse", "--text", vdm_extrap)
        self.assertEqual(vdm_parsed["summary"]["extrap_slp_hpa"], 927.0)
        self.assertEqual(vdm_parsed["summary"]["sfmr_wind_kt"], 137)
        self.assertEqual(vdm_parsed["summary"]["fl_wind_kt"], 131)

        milton_drop = (
            "UZNT13 KWBC 080801\n"
            "XXAA 58082 99270 70873 08177 99005 26642 06524 00048 26241 06024\n"
            "61616 NOAA9 1214A MILTON OB 07\n"
            "62626 MBL WND 05526 AEV 40001 DLM WND 24006 005169 WL150 06024 08\n"
            "1 REL 2700N08728W 073051 SPG 2702N08724W 074419 =\n"
            "XXBB 58088 99270 70873 08177 00005 26642\n"
        )
        drop_parsed = self.cli_json("recon-parse", "--text", milton_drop)
        dw = drop_parsed["summary"]["dropwindsonde"]
        self.assertEqual(dw["surface_pressure_hpa"], 1005.0)
        self.assertEqual((dw["surface_wind"]["dir_deg"], dw["surface_wind"]["speed_kt"]), (65, 24))

    def test_recon_rejects_invalid_inputs_without_tracebacks(self):
        for argv in (
            ("recon-parse", "--text", "random gibberish"),
            ("recon-parse", "--text", self.HDOB_FIXTURE, "--type", "invalid"),
            ("recon-parse", "--file", self.root / "missing.txt"),
        ):
            with self.subTest(argv=argv):
                code, _, err = run_cli(*argv)
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", err)


class SynopParseTests(ToolkitV2TestCase):
    SYNOP_FIXTURE = "\n".join(
        [
            "SMXX01 KWBC 121200",
            "AAXX 12124",
            "72357 32970 41812 10200 20100 39815 40132 52012 60021 70210 333 10350 20010=",
            "10384 11460 82799 00112 11056 21123 39999 40000 57025 69901 76362=",
            "03772 11580 60908 10050 29085 39500 40499 54000 69945 78080=",
        ]
    )

    def test_synop_decodes_temperatures_pressure_rollover_precip_and_section3_isolation(self):
        synop_file = self.root / "synop.txt"
        synop_file.write_text(self.SYNOP_FIXTURE, encoding="utf-8")
        res = self.cli_json("synop-parse", "--file", synop_file)
        self.assertEqual(res["report_count"], 3)

        r1, r2, r3 = res["reports"]
        # Report 1: positive temp, Section 3 max/min temps MUST NOT overwrite Section 1
        self.assertEqual(r1["station_id"], "72357")
        self.assertEqual(r1["air_temperature_c"], 20.0)
        self.assertEqual(r1["dewpoint_c"], 10.0)
        self.assertEqual(r1["station_pressure_hpa"], 981.5)
        self.assertEqual(r1["sea_level_pressure_hpa"], 1013.2)
        self.assertEqual(r1["pressure_tendency"]["change_hpa"], 1.2)
        self.assertEqual((r1["precipitation"]["status"], r1["precipitation"]["amount_mm"], r1["precipitation"]["period_hours"]), ("measurable", 2.0, 6))
        self.assertEqual((r1["weather"]["present_weather_code"], r1["weather"]["past_weather_1"], r1["weather"]["past_weather_2"]), (2, 1, 0))
        self.assertEqual(r1["trailing_sections_raw"], ["333", "10350", "20010"])

        # Report 2: negative temps, high wind 00112, 39999->999.9 / 40000->1000.0 rollover, falling tendency, trace 990
        self.assertEqual(r2["Nddff"]["wind_speed"], 112)
        self.assertEqual((r2["air_temperature_c"], r2["dewpoint_c"]), (-5.6, -12.3))
        self.assertEqual((r2["station_pressure_hpa"], r2["sea_level_pressure_hpa"]), (999.9, 1000.0))
        self.assertEqual(r2["pressure_tendency"]["change_hpa"], -2.5)
        self.assertEqual((r2["precipitation"]["status"], r2["precipitation"]["amount_mm"]), ("trace", 0.0))
        self.assertEqual(r2["weather"]["present_weather_code"], 63)

        # Report 3: RH group 29085, 39500->950.0 / 40499->1049.9 boundaries, steady 54000, tenths precip 994 -> 0.4 mm (tR=5 -> 1 h)
        self.assertEqual(r3["relative_humidity_pct"], 85)
        self.assertIsNone(r3["dewpoint_c"])
        self.assertEqual((r3["station_pressure_hpa"], r3["sea_level_pressure_hpa"]), (950.0, 1049.9))
        self.assertEqual(r3["pressure_tendency"]["change_hpa"], 0.0)
        self.assertEqual((r3["precipitation"]["status"], r3["precipitation"]["amount_mm"], r3["precipitation"]["period_hours"]), ("measurable", 0.4, 1))

    def test_synop_inline_text_and_error_handling(self):
        inline = "AAXX 12124 72357 32970 41812 10200 20100 39815 40132 52012 69997 70210="
        res = self.cli_json("synop-parse", "--text", inline)
        self.assertEqual(res["reports"][0]["precipitation"]["amount_mm"], 0.9)
        self.assertEqual(res["reports"][0]["precipitation"]["period_hours"], 3)

        for argv in (
            ("synop-parse", "--text", ""),
            ("synop-parse", "--text", "AAXX 12124 BADID"),
            ("synop-parse", "--file", self.root / "missing.synop"),
        ):
            with self.subTest(argv=argv):
                code, _, err = run_cli(*argv)
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", err)


class GnssPwvTests(ToolkitV2TestCase):
    SINEX_FIXTURE = "\n".join(
        [
            "%=TRO 2.00 NGL 26:001:00000 NGL 26:001:00000 26:001:86100 P ALGO",
            "+TROP/SOLUTION",
            "*SITE ____EPOCH___ TROTOT STDEV  TGNTOT _STD  TGETOT _STD",
            " ALGO 26:001:00000 2228.1   3.9    0.10 0.20   -0.05 0.20",
            " ALGO 26:001:00300  999.9   0.0    0.00 0.00    0.00 0.00",
            " ALGO 26:001:00600 2235.0   2.5    0.10 0.20   -0.05 0.20",
            "-TROP/SOLUTION",
        ]
    )

    def test_point_calculations_match_verified_algo_winter_and_summer(self):
        winter = self.cli_json(
            "gnss-pwv",
            "--trotot-mm",
            2228.1,
            "--lat",
            45.9558,
            "--elev-m",
            200.9,
            "--pressure-hpa",
            961.29,
            "--temp-k",
            259.66,
        )
        self.assertAlmostEqual(winter["zhd_mm"], 2188.59, places=2)
        self.assertAlmostEqual(winter["zwd_mm"], 39.51, places=2)
        self.assertAlmostEqual(winter["pi_factor"], 0.14680, places=4)
        self.assertAlmostEqual(winter["pwv_mm"], 5.80, places=2)

        summer = self.cli_json(
            "gnss-pwv",
            "--trotot-mm",
            2374.1,
            "--lat",
            45.9558,
            "--elev-m",
            200.9,
            "--pressure-hpa",
            977.26,
            "--temp-k",
            297.23,
        )
        self.assertAlmostEqual(summer["zhd_mm"], 2224.95, places=2)
        self.assertAlmostEqual(summer["zwd_mm"], 149.15, places=2)
        self.assertAlmostEqual(summer["pi_factor"], 0.16198, places=4)
        self.assertAlmostEqual(summer["pwv_mm"], 24.16, places=2)

    def test_sinex_plain_and_gzip_files(self):
        plain = self.root / "ALGO.2026.001.trop"
        plain.write_text(self.SINEX_FIXTURE, encoding="ascii")
        gz = self.root / "ALGO.2026.001.trop.gz"
        gz.write_bytes(gzip.compress(self.SINEX_FIXTURE.encode("ascii")))

        for path in (plain, gz):
            with self.subTest(path=path.name):
                res = self.cli_json(
                    "gnss-pwv",
                    "--file",
                    path,
                    "--lat",
                    45.9558,
                    "--elev-m",
                    200.9,
                    "--pressure-hpa",
                    961.29,
                    "--temp-k",
                    259.66,
                )
                self.assertEqual(res["site"], "ALGO")
                self.assertEqual(res["total_rows"], 3)
                self.assertEqual(res["missing_sentinel_count"], 1)
                self.assertEqual(res["valid_count"], 2)
                self.assertEqual(res["epochs"][0]["epoch_utc"], "2026-01-01T00:00:00Z")
                self.assertAlmostEqual(res["epochs"][0]["pwv_mm"], 5.80, places=2)

    def test_gnss_pwv_rejects_negative_zwd_sentinels_and_invalid_ranges(self):
        plain = self.root / "ALGO.2026.001.trop"
        plain.write_text(self.SINEX_FIXTURE, encoding="ascii")
        cases = [
            # Negative ZWD when sea-level 1000 hPa is used instead of station pressure
            ("gnss-pwv", "--trotot-mm", 2228.1, "--lat", 45.9558, "--elev-m", 200.9, "--pressure-hpa", 1000.0, "--temp-k", 259.66),
            # Negative ZWD across all epochs in SINEX file
            ("gnss-pwv", "--file", plain, "--lat", 45.9558, "--elev-m", 200.9, "--pressure-hpa", 1000.0, "--temp-k", 259.66),
            # 999.9 missing sentinel
            ("gnss-pwv", "--trotot-mm", 999.9, "--lat", 45.9558, "--elev-m", 200.9, "--pressure-hpa", 961.29, "--temp-k", 259.66),
            # Non-finite input
            ("gnss-pwv", "--trotot-mm", "nan", "--lat", 45.0, "--elev-m", 200.0, "--pressure-hpa", 961.0, "--temp-k", 260.0),
            # Celsius temperature mistakenly passed to --temp-k
            ("gnss-pwv", "--trotot-mm", 2228.1, "--lat", 45.0, "--elev-m", 200.0, "--pressure-hpa", 961.0, "--temp-k", 20.0),
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                code, _, err = run_cli(*argv)
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", err)


class CliSurfaceAndDocsHygieneTests(ToolkitV2TestCase):
    def test_help_lists_all_five_v2_subcommands(self):
        proc = run_subprocess("--help")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for cmd in ("grib-idx", "odim-inspect", "recon-parse", "synop-parse", "gnss-pwv"):
            self.assertIn(cmd, proc.stdout)

    def test_no_broken_relative_links_in_toolkit_references(self):
        for md_file in REFERENCES.glob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if target.startswith(("http://", "https://", "#")):
                    continue
                target_path = target.split("#", 1)[0]
                resolved = (md_file.parent / target_path).resolve()
                self.assertTrue(resolved.exists(), f"Broken link {target!r} in {md_file}")


if __name__ == "__main__":
    unittest.main()
