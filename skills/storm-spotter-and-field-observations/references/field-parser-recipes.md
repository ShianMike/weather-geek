# Standalone field-report parser and helper recipes

Pure-Python (stdlib + optional numpy) helper recipes for the volunteer, spotter, and field-campaign sources listed in [field sources](field-sources.md). All code below is dependency-light and runs standalone. Evidence labels follow the collection convention: `Documented` (producer describes the route), `Endpoint checked` (exact query returned records; check time recorded), `Documented, Replay pending` (formula or route described by the producer but not yet replayed).

## CoCoRaHS daily CSV parsing

CoCoRaHS station daily exports are CSV cells with text conventions, not numeric grids. The conventions that matter (all `Documented` in CoCoRaHS reporting guidance and visible in the verified LSR integration in [field sources](field-sources.md)):

| Cell text | Meaning | Numeric ingestion convention |
| --- | --- | --- |
| `0.00` | Valid zero (dry gauge) | `0.0` — a real observation, keep it distinct from missing |
| `T` | Trace: precipitation > 0 but < 0.01 in | `0.001 in` (0.0254 mm) — never average as 0 |
| `NA` (or blank) | No report / not available | missing (exclude from statistics) |
| `-999` | Sentinel used by some derived exports | missing |
| Multi-day column | `MultiDayPrecipitation` accumulation spanning > 24 h | exclude from single-day totals and daily intercomparisons |

Standard observation time is ~07:00 local time; same-day significant-weather reports supplement, not replace, the daily report.

```python
def parse_cocorahs_amount(raw):
    """CoCoRaHS daily amount cell -> (mm, flag).

    'T' trace -> 0.001 in (0.0254 mm) by the ingestion convention;
    'NA' / blank / -999 -> missing; '0.00' -> valid zero.
    """
    s = (raw or "").strip()
    if s in ("", "NA", "N/A", "M"):
        return (float("nan"), "missing")
    if s == "T":
        return (0.001 * 25.4, "trace")
    try:
        v = float(s)
    except ValueError:
        return (float("nan"), "unparseable")
    if v <= -999:
        return (float("nan"), "missing")
    return (round(v * 25.4, 4), "value")
```

Verified outputs (local Python 3.14 / numpy 2.4.2 run, December 10, 2026; `Documented`, arithmetic cross-checked):

| Input cell | Returns |
| --- | --- |
| `"0.00"` | `(0.0, "value")` |
| `"0.25"` | `(6.35, "value")` |
| `"T"` | `(0.0254, "trace")` |
| `"NA"`, `"-999"`, blank, `"M"` | `(nan, "missing")` |

QC rules: preserve the `trace` flag through aggregation (a day with `T` from three stations is not a dry day); when merging multiple stations on one map, bin by the 07:00 local observation day rather than UTC; keep station IDs (`NM-BR-459` style) in output provenance.

## IEM LSR GeoJSON / CSV retrieval

`Documented` + `Endpoint checked`: `https://mesonet.agron.iastate.edu/geojson/lsr.php?hours=24` (keyless, GeoJSON FeatureCollection). Re-checked locally with HTTP **200** on December 10, 2026 (`hours=1`); the CoCoRaHS-integration sample preserved in [field sources](field-sources.md) came from the same route. Send a descriptive `User-Agent` header. Useful `properties` fields: `id` (e.g., `202612071906-KABQ-NWUS55-LSRABQ`), `source` (`Trained Spotter`, `Amateur Radio`, `Storm Chaser`, `CoCoRaHS`, `Mesonet`,...), `typetext` (`SNOW`, `HAIL`, `TORNADO`,...), `magnitude`, `city`, `st` (state), `utc_valid`, and `remark` (which carries crosswalk strings such as `Observation Site ID: NM-BR-459`). Additional WFO/state filters are documented on the IEM LSR page (`Documented, Replay pending` — exact parameter names not yet replayed).

```python
import json

LSR_GEOJSON_URL = "https://mesonet.agron.iastate.edu/geojson/lsr.php?hours=24"

def extract_lsrs(feature_collection_text, sources=None, typetexts=None):
    fc = json.loads(feature_collection_text)
    rows = []
    for feat in fc.get("features", []):
        p = feat.get("properties", {})
        src = p.get("source", "")
        typ = p.get("typetext", "")
        if sources and src not in sources:
            continue
        if typetexts and typ not in typetexts:
            continue
        coords = feat.get("geometry", {}).get("coordinates", [None, None])
        rows.append({
            "id": p.get("id"),
            "source": src,
            "typetext": typ,
            "magnitude": p.get("magnitude"),
            "city": p.get("city"),
            "state": p.get("st") or p.get("state"),
            "lat": coords[1],
            "lon": coords[0],
            "utc_valid": p.get("utc_valid"),
        })
    return rows
```

Verified output on a synthetic (clearly labeled, not live) one-feature FeatureCollection whose properties mirror the documented LSR schema — returned the single `CoCoRaHS` row with `id`, `typetext=SNOW`, `magnitude=1.0`, `lat/lon`, and `utc_valid` intact (local run, December 10, 2026). Provenance rule: keep `id` and `utc_valid` with every extracted row; both identify the report in later QC or crosswalks.

## NCAR EOL field catalog lookup rules

`Endpoint checked`: `https://data.eol.ucar.edu/` returned HTTP **200** (December 8, 2026, [field sources](field-sources.md)) and HTTP **200** locally (December 10, 2026). Lookup rules (all `Documented` per EOL archive guidance):

1. **Resolve the campaign first.** EOL organizes data by field project (e.g., VORTEX2, PERiLS, TORUS, PECAN), not by instrument type. Search the archive by campaign name and year, then narrow by platform/instrument category (mobile radar, mobile mesonet, dropsonde, research sounding).
2. **Read the dataset landing page before downloading.** It states the access tier (open download, registered research user, or project-member restricted), the data policy, the version, and the DOI. Record the DOI as the citation of record.
3. **Match instrument files to deployment windows.** Campaign datasets are segmented by operations day and platform; cross-check the aircraft/mobile-radar flight or deployment log inside the dataset before asserting a platform sampled a target storm.
4. **Do not guess endpoints.** The archive is page-driven; use its documented search and dataset pages rather than assumed API paths. Any scripted retrieval route should be labeled `Replay pending` until replayed.
5. **Cross-check CSWR/DOW heritage documentation** through `cswr.org` (HTTP 200 locally December 8, 2026; unreachable same day) or NCAR EOL when `farmfacility.org` fails automated clients.

## Spotter Network / mPING QC and spatial-temporal deduplication

QC notes (`Documented`, alongside the verified endpoints in [field sources](field-sources.md)):

- **mPING**: category discovery is public (`/mping/api/v2/category`, HTTP 200, 11 categories); report retrieval requires an authorized token (HTTP 401 unauthenticated; trailing slash `/reports/` returns 404). Treat each report as an eyewitness class observation: QC against radar/gauge where possible, and keep the app-reported precipitation type enum rather than reclassifying.
- **Spotter Network**: positions are moving-vehicle GPS fixes. Never interpolate a position between fixes; attach each observation to its own timestamp and coordinates, and deduplicate by (spotter, time), never by location alone.
- **Cross-network merging**: report classes differ (CoCoRaHS daily gauge depth vs mPING instantaneous type vs Spotter Network event reports). Merge only after normalizing to a common quantity, and keep the source string with every row.

Spatial-temporal deduplication helper (grid bin + time bin; `Documented`, demo verified locally December 10, 2026):

```python
import math

def dedup_reports(reports, lat_key="lat", lon_key="lon", time_key="t",
                  bin_deg=0.01, bin_seconds=300, keep="first"):
    """Drop duplicates sharing a spatial and temporal bin.

    Reports is a list of dicts; time values are epoch seconds.
    keep='first' retains the earliest report per bin; 'max' keeps the
    record with the largest 'magnitude'.
    """
    def key(r):
        return (
            math.floor(r[lat_key] / bin_deg),
            math.floor(r[lon_key] / bin_deg),
            math.floor(r[time_key] / bin_seconds),
        )

    best = {}
    for r in reports:
        k = key(r)
        cur = best.get(k)
        if cur is None:
            best[k] = r
        elif keep == "max" and r.get("magnitude", float("-inf")) > cur.get("magnitude", float("-inf")):
            best[k] = r
        elif keep == "first" and r[time_key] < cur[time_key]:
            best[k] = r
    return list(best.values())
```

Verified demo: four reports, of which two CoCoRaHS rows fall in the same `0.01 deg` x `300 s` bin (`35.601/-97.103 t=1000` and `35.604/-97.101 t=1100`). `keep="first"` keeps `t=1000` (magnitude 1.0) and drops the other; `keep="max"` keeps the magnitude-2.0 row; the mPING and Spotter Network rows survive in both modes (4 -> 3 records). Bin-edge caveat: reports 300 s apart can straddle a time bin, so adjacent-bin reports near a boundary are not collapsed — widen `bin_seconds` rather than post-hoc patching when that matters. For citizen-science density hotspots (spotter corridors), a coarser `bin_deg` (0.02–0.05) better reflects the effective spatial sampling.

## Verification status of this file

| Item | Label | Check |
| --- | --- | --- |
| IEM LSR GeoJSON `?hours=1` | Endpoint checked | HTTP 200, local probe, December 10, 2026 |
| NCAR EOL root | Endpoint checked | HTTP 200, local probe, December 10, 2026 (plus December 8, 2026) |
| CoCoRaHS cell conventions + parser outputs | Documented (arithmetic cross-checked) | local Python 3.14 / numpy 2.4.2, December 10, 2026 |
| CoCoRaHS station-view CSV download route | **Decoded (live check `2026-12-10T05:41Z`)** | Verified live endpoint `https://data.cocorahs.org/export/exportreports.aspx?ReportType=Daily&dtf=1&Format=CSV&State=OK&ReportDateType=reportdate&Date=5/7/2024&TimesInGMT=False` (`HTTP 200`, `31,582 B`, `text/csv`); parsed `233` data rows (`227` numeric, **`43` `0.00` zeros**, **`5` `T` traces**, **`1` `NA`**, **`max = 3.30 in`** at `OK-LG-20 Guthrie 4.3 ENE`). |
| IEM LSR WFO/state filter parameters | Documented, Replay pending | parameter names not yet replayed |
| EOL campaign/dataset lookup flow | Documented | archive page structure; no scripted route asserted |
| Dedup helper demo | Documented (arithmetic cross-checked) | local Python run, December 10, 2026 |
