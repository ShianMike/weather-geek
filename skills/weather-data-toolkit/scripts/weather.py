"""Portable JSON command-line entry point for weather data workflows."""

import argparse
import json
import re
from math import isfinite
from pathlib import Path

from geo import checked_point, distance_km


CATALOG = Path(__file__).resolve().parents[1] / "references" / "catalog.json"
CATALOG_V2 = Path(__file__).resolve().parents[1] / "references" / "catalog_v2.json"


def load_merged_catalog():
    """Load the base catalog and merge additive catalog_v2 shard if present."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if CATALOG_V2.is_file():
        extra = json.loads(CATALOG_V2.read_text(encoding="utf-8"))
        sites = list(catalog["sites"]) + list(extra.get("sites", []))
        products = list(catalog["products"]) + list(extra.get("products", []))
        checked = max(
            str(catalog.get("source_checked_on", "")),
            str(extra.get("source_checked_on", "")),
        )
        return {
            "source_checked_on": checked,
            "sites": sites,
            "products": products,
        }
    return catalog


def country_code(value):
    code = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", code):
        raise argparse.ArgumentTypeError("use a two-letter country code, such as PH or JP")
    return code


def recon_type(value):
    norm = value.strip().lower().replace("-", "_")
    if norm == "drop":
        norm = "temp_drop"
    if norm not in ("auto", "hdob", "vdm", "recco", "temp_drop"):
        raise argparse.ArgumentTypeError(
            "choose one of auto, hdob, vdm, recco, or temp_drop"
        )
    return norm


def catalog_entries(args):
    catalog = load_merged_catalog()
    entries = catalog[args.collection]
    if args.country:
        entries = [entry for entry in entries if args.country in entry["countries"]]
    kind = getattr(args, "kind", None)
    if kind:
        entries = [entry for entry in entries if entry["kind"] == kind]
    if args.query:
        terms = args.query.casefold().split()
        matches = []
        for entry in entries:
            searchable = " ".join(str(value) for value in entry.values()).casefold()
            if all(term in searchable for term in terms):
                matches.append(entry)
        entries = matches
    result = {
        "coverage": "curated starter catalog",
        "source_checked_on": catalog["source_checked_on"],
    }
    near = getattr(args, "near", None)
    radius = getattr(args, "within_km", None)
    if radius is not None and (near is None or not isfinite(radius) or radius <= 0):
        raise ValueError("--within-km requires --near and a positive finite distance")
    if near is not None:
        latitude, longitude = checked_point(*near)
        ranked = sorted(
            ((distance_km((latitude, longitude), entry["latitude"], entry["longitude"]), entry) for entry in entries),
            key=lambda match: match[0],
        )
        entries = [
            dict(entry, distance_km=round(km, 3)) for km, entry in ranked if radius is None or km <= radius
        ]
        result["origin"] = {"latitude": latitude, "longitude": longitude}
        result["distance_basis"] = "approximate great-circle distance; coverage requires a product check"
    result[args.collection] = entries
    return result


def pagasa_stations(args):
    from pagasa import find_stations

    return find_stations(query=args.query, wigos_id=args.wigos_id)


def radolan_fetch(args):
    from dwd import fetch_rw

    return fetch_rw(args.output, at=args.at)


def radolan_sample(args):
    from radolan import read_rw_cell

    return read_rw_cell(args.file, cell=args.cell, point=args.point)


def metar_reports(args):
    from metar import fetch_metars

    return fetch_metars(args.stations, args.hours)


def goes_pixel(args):
    from goes import read_goes_pixel

    return read_goes_pixel(args.file, args.row, args.column)


def nexrad_gate(args):
    from nexrad import read_nexrad_gate

    return read_nexrad_gate(args.file, args.sweep, args.ray, args.moment, args.gate)


def nws_alerts(args):
    from nws_alerts import fetch_alerts, read_alert_file

    if args.file is not None:
        return read_alert_file(args.file)
    return fetch_alerts(area=args.area, point=args.point)


def bufkit_parse(args):
    from bufkit import parse_file

    return parse_file(args.file, forecast_hour=args.forecast_hour)


def metar_remarks(args):
    from metar import decode_remarks, decode_remarks_file

    if args.raw is not None:
        return {"reports": [decode_remarks(args.raw)]}
    return decode_remarks_file(args.file)


def era5_info(args):
    from era5 import era5_info

    return era5_info(*args.point, time=args.time)


def geo_vza(args):
    from geo import geostationary_viewing

    return geostationary_viewing(*args.point)


def grib_idx(args):
    from grib_idx import fetch_index_url, parse_index_file

    if args.file is not None:
        return parse_index_file(args.file, var=args.var, level=args.level, pattern=args.pattern)
    return fetch_index_url(args.url, var=args.var, level=args.level, pattern=args.pattern)


def odim_inspect(args):
    from odim import inspect_odim

    return inspect_odim(
        args.file,
        dataset=args.dataset,
        quantity=args.quantity,
        row=args.row,
        col=args.col,
    )


def recon_parse(args):
    from recon import parse_recon, parse_recon_file

    if args.file is not None:
        return parse_recon_file(args.file, bulletin_type=args.type)
    return parse_recon(args.text, bulletin_type=args.type)


def synop_parse(args):
    from synop import parse_synop_bulletin, parse_synop_file

    if args.file is not None:
        return parse_synop_file(args.file)
    return parse_synop_bulletin(args.text)


def gnss_pwv(args):
    from gnss_pwv import compute_pwv_point, parse_sinex_trop_file

    if args.file is not None:
        return parse_sinex_trop_file(
            args.file,
            lat=args.lat,
            elev_m=args.elev_m,
            pressure_hpa=args.pressure_hpa,
            temp_k=args.temp_k,
        )
    return compute_pwv_point(
        trotot_mm=args.trotot_mm,
        lat=args.lat,
        elev_m=args.elev_m,
        pressure_hpa=args.pressure_hpa,
        temp_k=args.temp_k,
    )


def product_kinds():
    """Product kinds offered by --kind, kept in sync with the catalog."""
    fallback = ("alert", "forecast", "hydrology", "radar", "reanalysis", "satellite", "sounding", "station")
    try:
        catalog = load_merged_catalog()
        kinds = tuple(sorted({entry["kind"] for entry in catalog["products"]}))
    except (OSError, ValueError, KeyError, TypeError):
        return fallback
    return kinds or fallback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    for name, collection, help_text in (
        ("radar-sites", "sites", "look up sourced radar locations"),
        ("products", "products", "find weather products and their access routes"),
    ):
        search = commands.add_parser(name, help=help_text)
        search.add_argument("--country", type=country_code, help="filter the catalog's country tags")
        search.add_argument("--query", help="case-insensitive search by name, identifier, or location")
        if collection == "products":
            search.add_argument("--kind", choices=product_kinds())
        else:
            search.add_argument("--near", nargs=2, type=float, metavar=("LAT", "LON"), help="rank sites by distance")
            search.add_argument("--within-km", type=float, help="return only sites within this distance of --near")
        search.set_defaults(run=catalog_entries, collection=collection)

    stations = commands.add_parser("pagasa-stations", help="look up live Philippine station metadata")
    station_filter = stations.add_mutually_exclusive_group()
    station_filter.add_argument("--query", help="match station names or identifiers")
    station_filter.add_argument("--wigos-id", help="retrieve one exact station")
    stations.set_defaults(run=pagasa_stations)

    download = commands.add_parser("radolan-fetch", help="download and verify a DWD RADOLAN RW grid")
    download.add_argument("--output", required=True, type=Path, help="new local output path")
    download.add_argument("--at", metavar="UTC", help="exact accumulation end, for example 2026-12-08T09:30Z")
    download.set_defaults(run=radolan_fetch)

    sample = commands.add_parser("radolan-pixel", help="inspect precipitation depth in a local DWD RADOLAN RW grid")
    sample.add_argument("file", type=Path)
    position = sample.add_mutually_exclusive_group(required=True)
    position.add_argument("--cell", nargs=2, type=int, metavar=("ROW", "COL"), help="zero-based grid indices")
    position.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"), help="coordinates in decimal degrees")
    sample.set_defaults(run=radolan_sample)

    metar = commands.add_parser("metar", help="fetch recent airport observations from NOAA")
    metar.add_argument("stations", nargs="+", metavar="ICAO")
    metar.add_argument("--hours", type=int, default=2, help="lookback in hours (1–24, default 2)")
    metar.set_defaults(run=metar_reports)

    goes = commands.add_parser("goes-pixel", help="inspect a pixel in a local GOES ABI L2 CMI file")
    goes.add_argument("file", type=Path)
    goes.add_argument("--row", type=int, required=True, help="zero-based y index")
    goes.add_argument("--column", type=int, required=True, help="zero-based x index")
    goes.set_defaults(run=goes_pixel)

    nexrad = commands.add_parser("nexrad-gate", help="inspect a gate in a local NEXRAD Level II volume")
    nexrad.add_argument("file", type=Path)
    nexrad.add_argument("--sweep", type=int, required=True, help="zero-based sweep index")
    nexrad.add_argument("--ray", type=int, required=True, help="zero-based ray index within the sweep")
    nexrad.add_argument("--moment", required=True, type=str.upper, help="moment name, for example REF or VEL")
    nexrad.add_argument("--gate", type=int, required=True, help="zero-based range gate index for the moment")
    nexrad.set_defaults(run=nexrad_gate)

    alerts = commands.add_parser("nws-alerts", help="list active NWS watches, warnings, and advisories")
    alert_source = alerts.add_mutually_exclusive_group(required=True)
    alert_source.add_argument("--area", help="two-letter state or marine code, such as TX")
    alert_source.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"), help="include alerts covering this point")
    alert_source.add_argument("--file", type=Path, help="decode a saved GeoJSON response instead of a live request")
    alerts.set_defaults(run=nws_alerts)

    bufkit = commands.add_parser("bufkit-parse", help="decode a saved BUFKIT .buf point-forecast sounding")
    bufkit.add_argument("file", type=Path)
    bufkit.add_argument("--forecast-hour", type=int, help="return one forecast hour's full profile instead of the initial hour")
    bufkit.set_defaults(run=bufkit_parse)

    remarks = commands.add_parser("metar-rmk", help="decode remarks in a raw METAR or SPECI report")
    remark_source = remarks.add_mutually_exclusive_group(required=True)
    remark_source.add_argument("--raw", help="one raw report, for example 'METAR KOUN 121253Z ...'")
    remark_source.add_argument("--file", type=Path, help="text file with one raw report per line")
    remarks.set_defaults(run=metar_remarks)

    era5 = commands.add_parser("era5-info", help="resolve a point on the ERA5 0.25-degree grid")
    era5.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"), required=True)
    era5.add_argument("--time", help="ISO 8601 timestamp; ERA5 steps are hourly")
    era5.set_defaults(run=era5_info)

    vza = commands.add_parser("geo-vza", help="rank geostationary satellites by viewing zenith angle for a point")
    vza.add_argument("--point", nargs=2, type=float, metavar=("LAT", "LON"), required=True)
    vza.set_defaults(run=geo_vza)

    idx_cmd = commands.add_parser("grib-idx", help="parse GRIB2 .idx or ECMWF .index files into HTTP byte ranges")
    idx_source = idx_cmd.add_mutually_exclusive_group(required=True)
    idx_source.add_argument("--file", type=Path, help="local .idx or .index file")
    idx_source.add_argument("--url", help="remote http:// or https:// .idx or .index URL")
    idx_cmd.add_argument("--var", help="filter by exact variable name (case-insensitive)")
    idx_cmd.add_argument("--level", help="filter by substring in the level field (case-insensitive)")
    idx_cmd.add_argument("--pattern", help="filter raw index lines by regular expression")
    idx_cmd.set_defaults(run=grib_idx)

    odim_cmd = commands.add_parser("odim-inspect", help="inspect ODIM_H5 (H5rad 2.x) PVOL or COMP radar HDF5 files")
    odim_cmd.add_argument("file", type=Path)
    odim_cmd.add_argument("--dataset", help="dataset group name or 1-based index (for example dataset1 or 1)")
    odim_cmd.add_argument("--quantity", help="quantity name (for example DBZH, VRADH, ACRR)")
    odim_cmd.add_argument("--row", type=int, help="zero-based ray or row index to decode")
    odim_cmd.add_argument("--col", type=int, help="zero-based gate or column index to decode")
    odim_cmd.set_defaults(run=odim_inspect)

    recon_cmd = commands.add_parser("recon-parse", help="decode NHC hurricane recon bulletins (HDOB, VDM, RECCO, TEMP DROP)")
    recon_source = recon_cmd.add_mutually_exclusive_group(required=True)
    recon_source.add_argument("--file", type=Path, help="local bulletin text file")
    recon_source.add_argument("--text", help="inline raw bulletin text")
    recon_cmd.add_argument("--type", type=recon_type, default="auto", help="auto (default), hdob, vdm, recco, or temp_drop")
    recon_cmd.set_defaults(run=recon_parse)

    synop_cmd = commands.add_parser("synop-parse", help="decode WMO FM 12 SYNOP surface observation bulletins")
    synop_source = synop_cmd.add_mutually_exclusive_group(required=True)
    synop_source.add_argument("--file", type=Path, help="local FM 12 SYNOP text file")
    synop_source.add_argument("--text", help="inline raw FM 12 SYNOP text")
    synop_cmd.set_defaults(run=synop_parse)

    pwv_cmd = commands.add_parser("gnss-pwv", help="compute Saastamoinen ZHD, Bevis Tm/Pi, and GNSS PWV from TROTOT or SINEX .trop")
    pwv_source = pwv_cmd.add_mutually_exclusive_group(required=True)
    pwv_source.add_argument("--trotot-mm", type=float, help="zenith total delay TROTOT in mm")
    pwv_source.add_argument("--file", type=Path, help="UNR IGS20 SINEX .trop or .trop.gz file")
    pwv_cmd.add_argument("--lat", type=float, required=True, help="antenna latitude in decimal degrees")
    pwv_cmd.add_argument("--elev-m", type=float, required=True, help="antenna orthometric height in meters")
    pwv_cmd.add_argument("--pressure-hpa", type=float, required=True, help="antenna surface pressure in hPa")
    pwv_cmd.add_argument("--temp-k", type=float, required=True, help="surface air temperature in Kelvin")
    pwv_cmd.set_defaults(run=gnss_pwv)

    args = parser.parse_args()
    try:
        output = json.dumps(args.run(args), indent=2, allow_nan=False)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
