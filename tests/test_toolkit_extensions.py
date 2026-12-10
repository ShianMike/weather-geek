"""Deterministic tests for the expanded weather-data toolkit.

Covers catalog integrity, the NWS alerts decoder, BUFKIT sounding parsing,
METAR remark decoding, ERA5 grid resolution, and geostationary viewing
geometry. All checks run in-process without network access so the suite is
reproducible on Windows and Linux.
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "weather-data-toolkit" / "scripts"
CATALOG = SCRIPTS.parent / "references" / "catalog.json"

ORIGINAL_SITES = {
    "BOR": ("Deutscher Wetterdienst", "Borkum", 53.564129, 6.748317),
    "BOO": ("Deutscher Wetterdienst", "Boostedt", 54.004381, 10.046899),
    "DRS": ("Deutscher Wetterdienst", "Dresden", 51.124639, 13.768639),
    "EIS": ("Deutscher Wetterdienst", "Eisberg", 49.540667, 12.402788),
    "ESS": ("Deutscher Wetterdienst", "Essen", 51.405649, 6.967111),
    "FBG": ("Deutscher Wetterdienst", "Feldberg", 47.873611, 8.003611),
    "FLD": ("Deutscher Wetterdienst", "Flechtdorf", 51.311197, 8.801998),
    "HNR": ("Deutscher Wetterdienst", "Hannover", 52.460083, 9.694533),
    "ISN": ("Deutscher Wetterdienst", "Isen", 48.174705, 12.101779),
    "MEM": ("Deutscher Wetterdienst", "Memmingen", 48.042145, 10.219222),
    "NEU": ("Deutscher Wetterdienst", "Neuhaus", 50.500114, 11.135034),
    "NHB": ("Deutscher Wetterdienst", "Neuheilenbach", 50.109656, 6.548328),
    "OFT": ("Deutscher Wetterdienst", "Offenthal", 49.984745, 8.712933),
    "PRO": ("Deutscher Wetterdienst", "Prötzel", 52.648667, 13.858212),
    "ROS": ("Deutscher Wetterdienst", "Rostock", 54.17566, 12.058076),
    "TUR": ("Deutscher Wetterdienst", "Türkheim", 48.585379, 9.782675),
    "UMD": ("Deutscher Wetterdienst", "Ummendorf", 52.160096, 11.176091),
    "MHP": ("Deutscher Wetterdienst", "Hohenpeißenberg", 47.801514, 11.009294),
    "98646": ("PAGASA", "Tagaytay", 14.142139, 121.022278),
    "98637": ("PAGASA", "Mactan", 10.322722, 123.980281),
    "47695": ("Japan Meteorological Agency", "Tokyo", 35.859722, 139.959722),
    "47773": ("Japan Meteorological Agency", "Osaka", 34.616389, 135.656389),
    "71": ("Bureau of Meteorology", "Sydney (Terrey Hills)", -33.701, 151.21),
    "KTLX": ("NOAA NEXRAD", "Oklahoma City", 35.33336, -97.27776),
}

ORIGINAL_PRODUCTS = {
    ("PAGASA", "PAGASA radar viewer", "radar"),
    ("PAGASA", "core.surface-based-observations.synop", "station"),
    ("Japan Meteorological Agency", "JMA weather radar", "radar"),
    ("Japan Meteorological Agency", "AMeDAS", "station"),
    ("Bureau of Meteorology", "IDR00004", "radar"),
    ("Bureau of Meteorology", "Weather Station Directory", "station"),
    ("NOAA NEXRAD", "NEXRAD Level II", "radar"),
    ("ECCC MSC GeoMet", "North American radar composite", "radar"),
    ("Deutscher Wetterdienst", "RADOLAN", "radar"),
    ("Deutscher Wetterdienst", "RADOLAN RW", "radar"),
    ("INMET", "Automatic weather stations", "station"),
    ("NOAA", "ABI Level 2 CMI", "satellite"),
    ("Japan Meteorological Agency", "AHI-L1b-FLDK", "satellite"),
    ("EUMETSAT", "EO:EUM:DAT:0662", "satellite"),
    ("NOAA Aviation Weather Center", "METAR", "station"),
    ("NASA GPM", "IMERG", "satellite"),
    ("ECMWF", "ECMWF Open Data", "forecast"),
}

EXPANDED_PRODUCTS = {
    ("Copernicus Climate Change Service / ECMWF", "ERA5"),
    ("NOAA National Weather Service", "BUFKIT"),
    ("NOAA National Weather Service", "api.weather.gov alerts"),
    ("NOAA National Severe Storms Laboratory", "MRMS"),
    ("EUMETNET OPERA", "OPERA radar network data"),
    ("NOAA", "ABI Level 1b"),
    ("NOAA", "GLM Level 2"),
    ("NOAA NCEI", "IGRA v2"),
    ("U.S. Geological Survey Water Mission Area", "USGS water geoservices"),
    ("NOAA NCEP", "aigfs"),
    ("NOAA National Severe Storms Laboratory", "WoFS"),
    ("NOAA NCEP", "URMA"),
    ("NOAA NCEP", "HAFS"),
    ("NOAA NSSL and university partners", "LMA"),
    ("EUMETNET MeteoAlarm", "MeteoAlarm CAP feeds"),
    ("Copernicus Emergency Management Service / ECMWF", "GloFAS"),
    ("NOAA NCEP", "HRRR"),
    ("NASA", "POWER"),
    ("IDEAM", "s3-radaresideam"),
    ("NOAA NCEP", "GFS 0.25-degree grids"),
}

EXPANDED_SITES = {
    "TDAL": ("FAA Terminal Doppler Weather Radar", 32.926, -96.968),
    "39": ("Bureau of Meteorology", -18.23, 127.66),
    "CZSKA": ("CHMI", 49.5011, 16.7885),
    "CZBRD": ("CHMI", 49.6583, 13.8178),
    "SKJAV": ("SHMU", 48.2556, 17.1524),
    "CHALB": ("MeteoSwiss", 47.2843, 8.512),
    "PLBRZ": ("IMGW-PIB", 50.3942, 20.083228),
    "FIKOR": ("FMI", 60.1285, 21.6434),
    "NOHUR": ("MET Norway", 59.627208, 10.564452),
    "SEKRN": ("SMHI", 67.708758, 20.617791),
    "47415": ("Japan Meteorological Agency", 43.13889, 141.00972),
    "WKR": ("Environment and Climate Change Canada", 43.96389, -79.57361),
    "1399BOG": ("IDEAM", 4.67517, -74.11398),
    "COR": ("IDEAM", 9.331, -75.283),
}

ALERTS_FIXTURE = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "id": "https://api.weather.gov/alerts/urn:oid:2.49.0.1.840.0.test.001.1",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[-77.1, 35.9], [-76.9, 35.9], [-76.9, 35.7], [-77.1, 35.7], [-77.1, 35.9]]],
            },
            "properties": {
                "id": "urn:oid:2.49.0.1.840.0.test.001.1",
                "event": "Tornado Warning",
                "headline": "Tornado Warning issued January 1 at 12:05PM EST by NWS Wakefield VA",
                "messageType": "Alert",
                "severity": "Extreme",
                "certainty": "Observed",
                "urgency": "Immediate",
                "sender": "NWSWakefieldVA",
                "senderName": "NWS Wakefield VA",
                "sent": "2024-01-01T12:05:00-05:00",
                "effective": "2024-01-01T12:05:00-05:00",
                "onset": "2024-01-01T12:05:00-05:00",
                "expires": "2024-01-01T12:45:00-05:00",
                "ends": "2024-01-01T12:45:00-05:00",
                "areaDesc": "City of Emporia, VA",
                "vtec": ["/O.NEW.KAKQ.TO.W.0001.240101T1705Z-240101T1745Z/"],
                "geocode": {"SAME": ["51590"], "UGC": ["VAC065", "VAC181"]},
                "affectedZones": [
                    "https://api.weather.gov/zones/forecast/VAC065",
                    "https://api.weather.gov/zones/forecast/VAC181",
                ],
            },
        },
        {
            "type": "Feature",
            "id": "https://api.weather.gov/alerts/urn:oid:2.49.0.1.840.0.test.002.1",
            "geometry": None,
            "properties": {
                "id": "urn:oid:2.49.0.1.840.0.test.002.1",
                "event": "Winter Weather Advisory",
                "messageType": "Update",
                "severity": "Moderate",
                "certainty": "Likely",
                "urgency": "Expected",
                "sender": "NWSPendletonOR",
                "senderName": "NWS Pendleton OR",
                "sent": "2024-01-01T11:00:00-08:00",
                "effective": "2024-01-01T12:00:00-08:00",
                "expires": "2024-01-02T06:00:00-08:00",
                "areaDesc": "Grande Ronde Valley",
                "vtec": ["/O.CON.KPDT.WW.Y.0012.240101T2000Z-240102T1400Z/"],
                "geocode": {"UGC": ["ORZ049"]},
                "affectedZones": ["https://api.weather.gov/zones/forecast/ORZ049"],
            },
        },
    ],
}

BUFKIT_FIXTURE = """
SNPARM = PRES;TMPC;TMWC;DWPC;THTE;DRCT;
SKNT;OMEG;CFRL;HGHT
STNPRM = SHOW;LIFT;SWET;KINX;LCLP;PWAT;TOTL;CAPE;LCLT;CINS;
EQLV;LFCT;BRCH

STID = KOUN STNM = 725580 TIME = 240701/1200
SLAT = 35.24 SLON = -97.46 SELV = 357.0
STIM = 0

SHOW = 4.20 LIFT = 2.10 SWET = 250.00 KINX = 30.00
LCLP = 861.30 PWAT = 28.28 TOTL = 50.00 CAPE = 2500.00
LCLT = 280.92 CINS = -50.00 EQLV = -9999.00 LFCT = -9999.00
BRCH = 20.00

PRES TMPC TMWC DWPC THTE DRCT SKNT OMEG
CFRL HGHT
1000.00 20.00 15.80 10.00 305.00 180.00 10.00 0.00
0.00 120.00
900.00 14.00 11.00 8.00 305.10 190.00 12.00 0.00
0.00 920.00
850.00 11.00 9.10 6.00 304.00 195.00 13.00 0.00
5.00 1450.00
700.00 5.00 3.50 -2.00 302.00 200.00 18.00 0.00
10.00 3120.00
500.00 -8.00 -10.00 -12.00 300.00 210.00 30.00 0.00
20.00 5700.00
400.00 -18.00 -9999.00 -9999.00 -9999.00 220.00 40.00 0.00
10.00 7350.00
300.00 -32.00 -9999.00 -9999.00 -9999.00 230.00 45.00 0.00
5.00 9500.00

STID = KOUN STNM = 725580 TIME = 240701/1500
SLAT = 35.24 SLON = -97.46 SELV = 357.0
STIM = 3

SHOW = -2.30 LIFT = -4.10 SWET = 320.00 KINX = 34.00
LCLP = 916.50 PWAT = 44.00 TOTL = 52.00 CAPE = 3200.00
LCLT = 295.70 CINS = 0.00 EQLV = 285.00 LFCT = 890.00
BRCH = 15.00

PRES TMPC TMWC DWPC THTE DRCT SKNT OMEG
CFRL HGHT
1000.00 30.00 26.50 24.00 350.00 180.00 12.00 0.00
0.00 357.00
925.00 26.00 23.80 22.00 348.00 185.00 13.00 0.00
0.00 900.00
850.00 22.00 20.10 18.00 346.50 190.00 14.00 0.00
5.00 1450.00
700.00 15.00 13.50 11.00 341.00 200.00 18.00 0.00
10.00 3120.00
500.00 -4.00 -6.00 -8.00 329.00 210.00 30.00 0.00
20.00 5700.00
400.00 -14.00 -9999.00 -9999.00 -9999.00 220.00 40.00 0.00
10.00 7350.00
300.00 -30.00 -9999.00 -9999.00 -9999.00 230.00 45.00 0.00
5.00 9500.00
STN YYMMDD/HHMM PMSL T2MS DWPC P01M
UWND VWND
725580 240701/1200 1005.00 20.00 10.00 0.00
2.00 -1.00
725580 240701/1500 1004.00 30.00 24.00 0.50
3.00 -2.00
"""


def load_catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def run_cli(*argv):
    """Run weather.main() in-process and return (exit_code, stdout, stderr)."""
    import weather

    out, err = io.StringIO(), io.StringIO()
    code = 0
    argv = ["weather.py", *map(str, argv)]
    with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
        try:
            weather.main()
        except SystemExit as exc:
            code = exc.code or 0
    return code, out.getvalue(), err.getvalue()


class ToolkitTestCase(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)


class CatalogTests(ToolkitTestCase):
    def test_original_sites_preserved_with_identical_fields(self):
        catalog = load_catalog()
        sites = {site["site_id"]: site for site in catalog["sites"]}
        for site_id, (operator, name, latitude, longitude) in ORIGINAL_SITES.items():
            site = sites[site_id]
            self.assertEqual(site["operator"], operator, site_id)
            self.assertEqual(site["name"], name, site_id)
            self.assertEqual(site["latitude"], latitude, site_id)
            self.assertEqual(site["longitude"], longitude, site_id)
        self.assertEqual(len(catalog["sites"]), 63)

    def test_original_and_expanded_products_are_intact(self):
        catalog = load_catalog()
        keys = {(product["operator"], product["product_id"], product["kind"]) for product in catalog["products"]}
        for entry in ORIGINAL_PRODUCTS:
            self.assertIn(entry, keys, entry)
        product_keys = {(product["operator"], product["product_id"]) for product in catalog["products"]}
        for entry in EXPANDED_PRODUCTS:
            self.assertIn(entry, product_keys, entry)
        self.assertEqual(len(catalog["products"]), 37)

    def test_expanded_sites_are_sourced_and_inside_coordinate_bounds(self):
        catalog = load_catalog()
        sites = {site["site_id"]: site for site in catalog["sites"]}
        for site_id, (operator, latitude, longitude) in EXPANDED_SITES.items():
            site = sites[site_id]
            self.assertEqual(site["operator"], operator, site_id)
            self.assertAlmostEqual(site["latitude"], latitude, places=5, msg=site_id)
            self.assertAlmostEqual(site["longitude"], longitude, places=5, msg=site_id)
        for site in catalog["sites"]:
            self.assertTrue(-90 <= site["latitude"] <= 90, site["site_id"])
            self.assertTrue(-180 <= site["longitude"] <= 180, site["site_id"])
            self.assertTrue(site["source_url"].startswith("https://"), site["site_id"])
        for product in catalog["products"]:
            self.assertTrue(product["source_url"].startswith("https://"), product["product_id"])

    def test_berlin_pro_constraint_holds_for_every_german_site(self):
        from geo import distance_km

        catalog = load_catalog()
        german = [site for site in catalog["sites"] if "DE" in site["countries"]]
        ranked = sorted(
            german, key=lambda site: distance_km((52.52, 13.405), site["latitude"], site["longitude"])
        )
        self.assertEqual(ranked[0]["site_id"], "PRO")
        pro_distance = distance_km((52.52, 13.405), ranked[0]["latitude"], ranked[0]["longitude"])
        self.assertLess(pro_distance, 100)
        for site in catalog["sites"]:
            if site["site_id"] == "PRO":
                continue
            distance = distance_km((52.52, 13.405), site["latitude"], site["longitude"])
            self.assertGreater(
                distance,
                pro_distance,
                f"{site['site_id']} sits closer to Berlin than PRO",
            )

    def test_cli_kind_choices_cover_every_catalog_kind(self):
        import weather

        catalog = load_catalog()
        kinds = sorted({product["kind"] for product in catalog["products"]})
        self.assertEqual(weather.product_kinds(), tuple(kinds))
        for kind in kinds:
            code, out, err = run_cli("products", "--kind", kind)
            self.assertEqual(code, 0, err)
            payload = json.loads(out)
            self.assertTrue(all(entry["kind"] == kind for entry in payload["products"]))
        code, out, err = run_cli("products", "--kind", "bogus")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", err)

    def test_cli_radar_sites_ranking_keeps_pro_first_near_berlin(self):
        code, out, err = run_cli(
            "radar-sites", "--country", "DE", "--near", 52.52, 13.405, "--within-km", 100
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["sites"][0]["site_id"], "PRO")
        self.assertTrue(all(site["distance_km"] <= 100 for site in payload["sites"]))


class NwsAlertsTests(ToolkitTestCase):
    def write_alerts(self):
        path = self.root / "alerts.json"
        path.write_text(json.dumps(ALERTS_FIXTURE), encoding="utf-8")
        return path

    def test_offline_file_decodes_vtec_polygon_and_null_geometry(self):
        from nws_alerts import read_alert_file

        payload = read_alert_file(self.write_alerts())
        self.assertEqual(payload["mode"], "offline")
        self.assertEqual(payload["count"], 2)
        warning, advisory = payload["alerts"]

        self.assertEqual(warning["event"], "Tornado Warning")
        self.assertEqual(warning["area_basis"], "polygon")
        self.assertEqual(warning["geometry_type"], "Polygon")
        self.assertEqual(warning["ugc_codes"], ["VAC065", "VAC181"])
        self.assertEqual(warning["same_codes"], ["51590"])
        (vtec,) = warning["vtec"]
        self.assertEqual(
            (vtec["product_class"], vtec["action"], vtec["office"], vtec["phenomenon"], vtec["significance"]),
            ("O", "NEW", "KAKQ", "TO", "W"),
        )
        self.assertEqual(vtec["event_tracking_number"], 1)
        self.assertEqual(vtec["begin_utc"], "2024-01-01T17:05:00Z")
        self.assertEqual(vtec["end_utc"], "2024-01-01T17:45:00Z")
        self.assertEqual(vtec["action_meaning"], "new event")
        self.assertEqual(warning["severity"], "Extreme")

        self.assertEqual(advisory["event"], "Winter Weather Advisory")
        self.assertEqual(advisory["area_basis"], "ugc_zones")
        self.assertIsNone(advisory["geometry_type"])
        self.assertEqual(advisory["ugc_codes"], ["ORZ049"])
        self.assertEqual(advisory["same_codes"], [])
        (vtec,) = advisory["vtec"]
        self.assertEqual(vtec["action"], "CON")
        self.assertEqual(vtec["action_meaning"], "event continues")
        self.assertEqual(vtec["end_utc"], "2024-01-02T14:00:00Z")

    def test_live_request_uses_compliant_headers_and_exact_filters(self):
        import nws_alerts

        captured = {}

        def fake_get_bytes(url, *, max_bytes, accept, user_agent):
            captured.update(url=url, accept=accept, user_agent=user_agent)
            return json.dumps(ALERTS_FIXTURE).encode()

        with patch.object(nws_alerts, "get_bytes", side_effect=fake_get_bytes):
            payload = nws_alerts.fetch_alerts(area="or")
        self.assertEqual(captured["url"], "https://api.weather.gov/alerts/active?area=OR")
        self.assertTrue(captured["user_agent"].startswith("WeatherDataToolkit/"))
        self.assertEqual(captured["accept"], "application/geo+json")
        self.assertEqual(payload["mode"], "live")
        self.assertEqual(payload["request_url"], captured["url"])
        self.assertEqual(payload["count"], 2)

        with patch.object(nws_alerts, "get_bytes", side_effect=fake_get_bytes):
            nws_alerts.fetch_alerts(point=(45.52, -122.68))
        self.assertEqual(
            captured["url"], "https://api.weather.gov/alerts/active?point=45.52%2C-122.68"
        )

        with self.assertRaisesRegex(ValueError, "exactly one"):
            nws_alerts.fetch_alerts()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            nws_alerts.fetch_alerts(area="TX", point=(35.2, -97.4))
        with self.assertRaisesRegex(ValueError, "two-letter"):
            nws_alerts.fetch_alerts(area="TEXAS")
        with self.assertRaisesRegex(ValueError, "latitude"):
            nws_alerts.fetch_alerts(point=(95.0, 0.0))

    def test_malformed_alert_responses_are_distinct_errors(self):
        from nws_alerts import parse_alerts

        with self.assertRaisesRegex(ValueError, "not valid JSON"):
            parse_alerts(b"{broken", mode="offline")
        with self.assertRaisesRegex(ValueError, "list of features"):
            parse_alerts(json.dumps({"features": "nope"}).encode(), mode="offline")
        with self.assertRaisesRegex(ValueError, "without properties"):
            parse_alerts(json.dumps({"features": [{"type": "Feature"}]}).encode(), mode="offline")
        with self.assertRaisesRegex(ValueError, "unrecognized VTEC"):
            from nws_alerts import decode_vtec

            decode_vtec("/O.NEW.KAKQ.TO.W.0001.240101T1705Z-240101T1745Z")

    def test_cli_offline_mode_and_missing_source(self):
        code, out, err = run_cli("nws-alerts", "--file", self.write_alerts())
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["count"], 2)
        self.assertEqual(payload["mode"], "offline")
        code, out, err = run_cli("nws-alerts")
        self.assertEqual(code, 2)
        self.assertIn("required", err)


class BufkitTests(ToolkitTestCase):
    def write_bufkit(self):
        path = self.root / "oun.buf"
        path.write_text(BUFKIT_FIXTURE, encoding="utf-8", newline="\n")
        return path

    def test_parses_wrapped_headers_missing_values_and_surface_series(self):
        from bufkit import parse_file

        doc = parse_file(self.write_bufkit())
        self.assertEqual(doc["station"]["station_id"], "KOUN")
        self.assertEqual(
            doc["sounding_parameters"],
            ["PRES", "TMPC", "TMWC", "DWPC", "THTE", "DRCT", "SKNT", "OMEG", "CFRL", "HGHT"],
        )
        self.assertEqual(len(doc["station_parameters"]), 13)
        self.assertEqual(doc["forecast_hours"], [0, 3])
        self.assertIsNone(doc["selected_forecast_hour"])

        (profile,) = doc["profiles"]
        self.assertEqual(profile["forecast_hour"], 0)
        self.assertEqual(profile["valid_time_utc"], "2024-07-01T12:00:00Z")
        self.assertEqual(len(profile["levels"]), 7)
        level = profile["levels"][5]
        self.assertEqual(level["PRES"], 400.0)
        self.assertIsNone(level["DWPC"])
        self.assertIsNone(level["THTE"])
        self.assertEqual(level["SKNT"], 40.0)
        self.assertIsNone(profile["station_values"]["EQLV"])
        self.assertIsNone(profile["station_values"]["LFCT"])
        self.assertEqual(profile["station_values"]["LCLP"], 861.3)

        self.assertEqual(len(doc["station_series"]), 2)
        self.assertEqual(doc["station_series"][1]["forecast_hour"], 3)
        self.assertEqual(doc["station_series"][1]["valid_time_utc"], "2024-07-01T15:00:00Z")
        surface = doc["surface_series"]
        self.assertEqual(len(surface), 2)
        self.assertEqual(surface[1]["values"]["P01M"], 0.5)
        self.assertEqual(surface[0]["values"]["UWND"], 2.0)

    def test_thermodynamic_summaries_match_hand_computed_values(self):
        from bufkit import parse_file

        (profile,) = parse_file(self.write_bufkit())["profiles"]
        summary = profile["thermodynamics"]
        self.assertEqual(
            summary["parcel_origin"],
            {"pressure_hpa": 1000.0, "temperature_c": 20.0, "dewpoint_c": 10.0},
        )
        self.assertAlmostEqual(summary["lcl"]["pressure_hpa"], 861.3, delta=0.5)
        self.assertAlmostEqual(summary["lcl"]["temperature_c"], 7.78, delta=0.05)
        self.assertAlmostEqual(summary["freezing_level"]["pressure_hpa"], 623.08, delta=0.2)
        self.assertAlmostEqual(summary["freezing_level"]["height_m"], 4112.3, delta=1.0)
        self.assertAlmostEqual(summary["precipitable_water_mm"], 28.28, delta=0.3)
        self.assertEqual(summary["sb_cape_j_per_kg"], 0.0)
        self.assertEqual(summary["sb_cin_j_per_kg"], 0.0)
        self.assertIsNone(summary["lfc_pressure_hpa"])

    def test_forecast_hour_selection_returns_that_profile(self):
        from bufkit import parse_file

        doc = parse_file(self.write_bufkit(), forecast_hour=3)
        self.assertEqual(doc["selected_forecast_hour"], 3)
        (profile,) = doc["profiles"]
        self.assertEqual(profile["valid_time_utc"], "2024-07-01T15:00:00Z")
        summary = profile["thermodynamics"]
        self.assertAlmostEqual(summary["lcl"]["pressure_hpa"], 916.57, delta=0.3)
        self.assertAlmostEqual(summary["sb_cape_j_per_kg"], 1053.5, delta=25.0)
        self.assertGreater(summary["sb_cape_j_per_kg"], 500)
        self.assertGreater(summary["sb_cin_j_per_kg"], 0)
        self.assertAlmostEqual(summary["lfc_pressure_hpa"], 648.25, delta=5.0)
        self.assertEqual(profile["surface_values"]["P01M"], 0.5)
        self.assertEqual(profile["station_values"]["EQLV"], 285.0)
        self.assertNotIn("station_series", doc)

    def test_missing_forecast_hour_and_malformed_files_fail_cleanly(self):
        from bufkit import parse_bufkit, parse_file

        with self.assertRaisesRegex(ValueError, "available: 0 to 3"):
            parse_file(self.write_bufkit(), forecast_hour=6)

        minimal = (
            "SNPARM = PRES;TMPC;DWPC\nSTNPRM = CAPE\n\n"
            "STID = KOUN STNM = 725580 TIME = 240701/1200\n"
            "SLAT = 35.24 SLON = -97.46 SELV = 357.0\n"
            "STIM = 0\n\nCAPE = 12.00\n\nPRES TMPC DWPC\n1000.00 20.00 10.00\n"
        )
        with self.assertRaisesRegex(ValueError, "truncated or misaligned"):
            parse_bufkit(minimal + "900.00 14.00\n")
        with self.assertRaisesRegex(ValueError, "non-numeric"):
            parse_bufkit(minimal + "900.00 14.00 warm\n")
        with self.assertRaisesRegex(ValueError, "no station blocks"):
            parse_bufkit("SNPARM = PRES\nSTNPRM = CAPE\n")
        with self.assertRaisesRegex(ValueError, "STNPRM"):
            parse_bufkit("SNPARM = PRES\n\nSTID = K\n")
        with self.assertRaisesRegex(ValueError, "truncated station block"):
            parse_bufkit(
                "SNPARM = PRES\nSTNPRM = CAPE\n\nSTID = KOUN STNM = 1 TIME = 240701/1200\nSLAT = 1.0\n"
            )

    def test_cli_decodes_bufkit_file(self):
        code, out, err = run_cli("bufkit-parse", self.write_bufkit(), "--forecast-hour", 3)
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["selected_forecast_hour"], 3)
        self.assertGreater(
            payload["profiles"][0]["thermodynamics"]["sb_cape_j_per_kg"], 500
        )


class MetarRmkTests(ToolkitTestCase):
    def decode(self, report):
        from metar import decode_remarks

        return decode_remarks(report)

    def test_slp_rollover_across_950_to_1049_hpa(self):
        self.assertEqual(
            self.decode("METAR KOUN 121253Z RMK SLP999")["sea_level_pressure"]["hpa"], 999.9
        )
        self.assertEqual(
            self.decode("METAR KOUN 121253Z RMK SLP001")["sea_level_pressure"]["hpa"], 1000.1
        )
        self.assertEqual(
            self.decode("METAR KOUN 121253Z RMK SLP132")["sea_level_pressure"]["hpa"], 1013.2
        )
        self.assertEqual(
            self.decode("METAR KOUN 121253Z RMK SLP982")["sea_level_pressure"]["hpa"], 998.2
        )
        missing = self.decode("METAR KOUN 121253Z RMK SLPNO")["sea_level_pressure"]
        self.assertEqual((missing["hpa"], missing["status"]), (None, "not_available"))

    def test_signed_tenths_temperatures(self):
        temperatures = self.decode("METAR KOUN 121253Z RMK T10561123")["precise_temperatures"]
        self.assertEqual(temperatures["air_temperature_c"], -5.6)
        self.assertEqual(temperatures["dew_point_c"], -12.3)
        warm = self.decode("METAR KOUN 121253Z RMK T01780094")["precise_temperatures"]
        self.assertEqual((warm["air_temperature_c"], warm["dew_point_c"]), (17.8, 9.4))

    def test_precipitation_groups_separate_trace_from_missing_and_synoptic_hours(self):
        report = self.decode(
            "METAR KOKX 070356Z RMK AO2 P0000 60002 P//// 70012 T00560022"
        )
        hourly, three_hourly, missing, daily = report["precipitation"]
        self.assertEqual((hourly["status"], hourly["amount_in"]), ("trace", 0.0))
        self.assertEqual((three_hourly["period_hours"], three_hourly["amount_in"]), (3, 0.02))
        self.assertEqual((missing["status"], missing["amount_in"]), ("missing", None))
        self.assertEqual((daily["period_hours"], daily["amount_in"]), (24, 0.12))
        six_hour = self.decode("METAR KOUN 120656Z RMK 60012")["precipitation"][0]
        self.assertEqual(six_hour["period_hours"], 6)

    def test_peak_wind_rvr_and_pressure_tendency(self):
        report = self.decode(
            "SPECI KOKX 070356Z R17L/6000FT R23/1000V2000FT/N RMK AO2 "
            "PK WND 27034/56 PRESRR RVRNO"
        )
        self.assertEqual(report["report_type"], "SPECI")
        self.assertEqual(
            (report["peak_wind"]["direction_deg"], report["peak_wind"]["speed_kt"], report["peak_wind"]["minute_past_hour"]),
            (270, 34, 56),
        )
        self.assertEqual(report["pressure_tendency"]["code"], "PRESRR")
        runway, variable = report["runway_visual_range"][:2]
        self.assertEqual(
            (runway["runway"], runway["visibility_min"], runway["unit"]),
            ("17L", 6000, "feet"),
        )
        self.assertEqual(
            (variable["runway"], variable["visibility_min"], variable["visibility_max"]),
            ("23", 1000, 2000),
        )
        self.assertEqual(variable["trend"], "no_change")
        self.assertEqual(report["runway_visual_range"][-1]["raw"], "RVRNO")
        automated = self.decode("METAR KTLX 120053Z RMK AO1A")["automated_station"]
        self.assertEqual(
            (automated["code"], automated["precipitation_discriminator"], automated["augmented"]),
            ("AO1A", False, True),
        )

    def test_reports_without_remarks_and_reports_from_files(self):
        plain = self.decode("METAR KOUN 121253Z 21014KT 10SM CLR 17/15 1002")
        self.assertIsNone(plain["remarks_raw"])
        self.assertEqual(plain["station_id"], "KOUN")
        self.assertEqual((plain["observed_day_utc"], plain["observed_time_utc"]), (12, "1253Z"))
        self.assertEqual(plain["undecoded_remarks"], [])

        path = self.root / "reports.txt"
        path.write_text(
            "METAR KOUN 121253Z RMK AO2 SLP132\r\n\r\nSPECI KOKX 070356Z RMK PRESFR\n",
            encoding="utf-8",
        )
        from metar import decode_remarks_file

        payload = decode_remarks_file(path)
        self.assertEqual(len(payload["reports"]), 2)
        self.assertEqual(payload["reports"][1]["pressure_tendency"]["code"], "PRESFR")

    def test_invalid_reports_and_cli_failures(self):
        from metar import decode_remarks

        for bad in ("", "not a metar", "METAR 121253Z", "KOUN 12125Z"):
            with self.assertRaisesRegex(ValueError, "report|station|observation time"):
                decode_remarks(bad)

        code, out, err = run_cli("metar-rmk", "--raw", "METAR KOUN 121253Z RMK SLP132")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["reports"][0]["sea_level_pressure"]["hpa"], 1013.2)
        code, out, err = run_cli("metar-rmk", "--raw", "gibberish")
        self.assertEqual(code, 1)
        self.assertIn("report", err)
        self.assertNotIn("Traceback", err)


class Era5Tests(ToolkitTestCase):
    def test_western_longitudes_normalize_and_snap_to_the_quarter_grid(self):
        from era5 import era5_info

        result = era5_info(52.52, -97.44)
        self.assertEqual(result["normalized_longitude_deg_east"], 262.56)
        self.assertEqual(result["nearest_node"], {"latitude": 52.5, "longitude": 262.5})
        self.assertEqual(result["point"], {"latitude": 52.52, "longitude": -97.44})
        self.assertEqual(result["grid"]["longitude_deg_east"], [0.0, 359.75])
        self.assertEqual(result["grid"]["latitude_deg"], [90.0, -90.0])
        self.assertEqual(result["latitude_axis"]["example_selection"], "ds.sel(latitude=slice(90, -90))")

        self.assertEqual(era5_info(0.0, -0.1)["nearest_node"]["longitude"], 0.0)
        self.assertEqual(era5_info(0.0, 180.0)["nearest_node"]["longitude"], 180.0)
        self.assertEqual(era5_info(0.0, 179.9)["nearest_node"]["longitude"], 180.0)
        self.assertEqual(era5_info(-33.9, 151.0)["nearest_node"], {"latitude": -34.0, "longitude": 151.0})

    def test_cosine_weight_and_analysis_ready_copies(self):
        from era5 import era5_info

        result = era5_info(52.52, -97.44)
        self.assertAlmostEqual(result["cos_latitude_weight"], 0.608761, places=5)
        copies = result["analysis_ready_copies"]
        self.assertEqual(
            copies["arco_era5_zarr_v3"],
            "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3",
        )
        self.assertEqual(
            copies["nsf_ncar_era5_prefixes"],
            [
                "s3://nsf-ncar-era5/e5.oper.an.sfc",
                "s3://nsf-ncar-era5/e5.oper.an.pl",
                "s3://nsf-ncar-era5/e5.oper.fc.sfc.accumu",
                "s3://nsf-ncar-era5/e5.oper.invariant",
            ],
        )

    def test_time_resolves_to_the_containing_era5_hour(self):
        from era5 import era5_info

        result = era5_info(52.52, -97.44, time="2026-12-10T14:30Z")
        self.assertEqual(result["time"]["requested_utc"], "2026-12-10T14:30:00Z")
        self.assertEqual(result["time"]["era5_hour_utc"], "2026-12-10T14:00:00Z")
        naive = era5_info(0.0, 0.0, time="2026-12-10T14:30")
        self.assertEqual(naive["time"]["requested_utc"], "2026-12-10T14:30:00Z")
        with self.assertRaisesRegex(ValueError, "ISO 8601"):
            era5_info(0.0, 0.0, time="2026-13-10T14:30Z")
        with self.assertRaisesRegex(ValueError, "latitude"):
            era5_info(91.0, 0.0)

    def test_cli_resolves_the_requested_point(self):
        code, out, err = run_cli("era5-info", "--point", 52.52, -97.44, "--time", "2026-12-10T14:30Z")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["nearest_node"]["longitude"], 262.5)
        self.assertEqual(payload["time"]["era5_hour_utc"], "2026-12-10T14:00:00Z")


class GeoVzaTests(ToolkitTestCase):
    def test_berlin_ranking_flags_high_angles_and_off_disk(self):
        from geo import geostationary_viewing

        result = geostationary_viewing(52.52, 13.405)
        self.assertEqual(result["best_satellite"], "Meteosat-12")
        angles = [entry["viewing_zenith_angle_deg"] for entry in result["satellites"]]
        self.assertEqual(angles, sorted(angles))
        self.assertEqual(len(result["satellites"]), 8)
        self.assertAlmostEqual(result["geometry"]["off_disk_central_angle_deg"], 81.309, places=2)

        by_name = {entry["satellite"]: entry for entry in result["satellites"]}
        meteosat = by_name["Meteosat-12"]
        self.assertAlmostEqual(meteosat["viewing_zenith_angle_deg"], 61.326, delta=0.05)
        self.assertEqual(meteosat["status"], "nominal")
        self.assertTrue(meteosat["visible"])
        self.assertAlmostEqual(meteosat["elevation_deg"], 90.0 - 61.326, delta=0.05)

        insat = by_name["INSAT-3DS"]
        self.assertAlmostEqual(insat["viewing_zenith_angle_deg"], 85.837, delta=0.05)
        self.assertEqual(insat["status"], "high_viewing_angle")
        self.assertTrue(insat["visible"])

        goes_east = by_name["GOES-19"]
        self.assertGreater(goes_east["central_angle_deg"], result["geometry"]["off_disk_central_angle_deg"])
        self.assertEqual(goes_east["status"], "off_disk")
        self.assertFalse(goes_east["visible"])
        self.assertGreater(goes_east["viewing_zenith_angle_deg"], 90.0)

    def test_subsattellite_point_sees_the_satellite_at_zenith(self):
        from geo import geostationary_viewing, GEOSTATIONARY_RADIUS_KM, EARTH_RADIUS_KM

        result = geostationary_viewing(0.0, 0.0)
        meteosat = {entry["satellite"]: entry for entry in result["satellites"]}["Meteosat-12"]
        self.assertAlmostEqual(meteosat["viewing_zenith_angle_deg"], 0.0, places=6)
        self.assertAlmostEqual(meteosat["elevation_deg"], 90.0, places=6)
        self.assertAlmostEqual(meteosat["slant_range_km"], GEOSTATIONARY_RADIUS_KM - EARTH_RADIUS_KM, delta=1.0)
        self.assertEqual(meteosat["status"], "nominal")

    def test_the_antipode_is_off_disk_for_the_nearest_satellite(self):
        from geo import geostationary_viewing

        result = geostationary_viewing(0.0, -180.0)
        meteosat = {entry["satellite"]: entry for entry in result["satellites"]}["Meteosat-12"]
        self.assertEqual(meteosat["status"], "off_disk")
        self.assertFalse(meteosat["visible"])
        self.assertAlmostEqual(meteosat["central_angle_deg"], 180.0, places=3)
        himawari = {entry["satellite"]: entry for entry in result["satellites"]}["Himawari-9"]
        self.assertAlmostEqual(himawari["central_angle_deg"], 39.3, delta=0.2)
        self.assertEqual(himawari["status"], "nominal")

    def test_cli_ranks_satellites_for_a_point(self):
        code, out, err = run_cli("geo-vza", "--point", 52.52, 13.405)
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["best_satellite"], "Meteosat-12")
        self.assertEqual(payload["ranking"][0], "Meteosat-12")
        self.assertEqual(len(payload["satellites"]), 8)


class CliSurfaceTests(ToolkitTestCase):
    def test_help_lists_every_new_subcommand(self):
        code, out, err = run_cli("--help")
        self.assertEqual(code, 0, err)
        for command in ("nws-alerts", "bufkit-parse", "metar-rmk", "era5-info", "geo-vza"):
            self.assertIn(command, out)
        self.assertIn("radar-sites", out)

    def test_invalid_arguments_exit_without_tracebacks(self):
        for argv in (
            ("era5-info",),
            ("geo-vza", "--point", "nan", "0"),
            ("bufkit-parse", self.root / "missing.buf"),
            ("nws-alerts", "--file", self.root / "missing.json"),
        ):
            with self.subTest(argv=argv):
                code, out, err = run_cli(*argv)
                self.assertNotEqual(code, 0)
                self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
