# Rainfields archive notes

| Need | Route |
| --- | --- |
| View national or site imagery | Use the Bureau's public radar map for display. Its distribution guide lists the national mosaic `IDR00004` and station-specific image codes, including some velocity and rain-accumulation views. [Bureau radar maps](https://www.bom.gov.au/news-and-media/explore-our-rain-radar-and-weather-maps) · [Radar image guide](https://www.bom.gov.au/catalogue/Bureau_of_Meteorology_radar_images_user_guide.pdf) |
| Read numerical estimates | Use [NCI's Rainfields 3 archive](https://thredds.nci.org.au/thredds/catalog/rq0/rainfields3/catalog.html) for available sites, product types, and days. Also check the file's packing and coverage. [Rainfields 3 collection and license](https://opus.nci.org.au/spaces/NDP/pages/399803636/Rainfields+Products) |
| Read historical measurements from a polar sweep | Check the separate NCI AURA Level 1, 1b and 2 product guides for their processing, coverage, latency and licensing. The archive levels describe AURA processing. [NCI operational radar collections](https://opus.nci.org.au/spaces/NDP/pages/399803630/Operational+Radars+rq0) |
| Request operational data | The Bureau documents Rainfields estimates and nowcasts through its registered-user service. Confirm the product, response type, terms, and entitlement before relying on that service. [Bureau service specification, radar](https://www.bom.gov.au/sites/default/files/2026-10/public-weather-service-level-specification-2026-2027.pdf#page=21) |

## Route matrix on NCI THREDDS (checked 10 December 2026)

NCI THREDDS publishes one catalog per data project, hung off `https://thredds.nci.org.au/thredds/catalog/`
and listed at the server root as `catalogs/<code>/catalog.html` (`66` project codes were listed). The
`<code>` is a project code, not a product name, and the same short form does not resolve for every project.

| Route | Response | What it actually serves |
| --- | --- | --- |
| `catalog/catalogs/rq0/catalog.html` | `HTTP 200` | AURA operational radar: one numeric directory per site (`1`, `10`, `71`, `105`, …), plus `example`, `rq0_level1_readme.pdf` and `rq0_level1_license-cc4.pdf` |
| `catalog/rq0/catalog.html` (short form) | `HTTP 200` | Same catalog; `rq0` resolves at the server root as well as under `catalogs/` |
| `catalog/rq0/rainfields3/catalog.html` | `HTTP 200` | **Rainfields 3**: site directories (`1`, `10`, `105`, …) with `rainfields3`, `RAINFIELDS3_Support_Guide_v1.0.pdf`, `rq0_rainfields3_readme.pdf`, `rq0-rainfields3-license-cc4-by-nc.pdf` |
| `catalog/catalogs/ob53/catalog.html` | `HTTP 200` | Catalog name `Bureau of Meteorology BARRA2`; links to `BARRA2/` and a "licence and readme" node |
| `catalog/catalogs/rr2/catalog.html` | `HTTP 200` | `Australian geophysical data collection - netCDF` — airborne magnetics/radiometrics and ground gravity. **Not Rainfields** |
| `catalog/rr2/...`, `catalog/ob53/...` (short form) | `HTTP 404` | `rr2` and `ob53` only resolve under `catalogs/`; `rq0` is the exception that also answers at the root |

So Rainfields 3 is `rq0/rainfields3`, AURA polar radar is the rest of `rq0`, and BARRA-R2 is `ob53` under
`catalogs/`. A request built on "`rr2` = Rainfields" returns a catalog that exists, which is worse than a
`404`: it lists geophysics datasets and the mistake survives a status check. Verify the catalog *title*, not
just the status code.

## Licensing: two different Creative Commons licences

The Rainfields 3 and AURA collections sit under the same `rq0` project but do not share terms. Both are
verifiable from files in the catalog, which is why the licence document, not the skill text, is the
authority.

| Collection | Licence | Evidence |
| --- | --- | --- |
| Rainfields 3 (`rq0/rainfields3`) | **`CC BY-NC 4.0`** (non-commercial) | Catalog lists `rq0-rainfields3-license-cc4-by-nc.pdf`; the [Rainfields Products page](https://opus.nci.org.au/spaces/NDP/pages/399803636/Rainfields+Products) states `CC BY-NC 4.0` (`HTTP 200` on 2026-12-10) |
| AURA operational radar level 1 (`rq0/<site>`) | **`CC BY 4.0`** (attribution only) | `rq0_level1_license-cc4.pdf` (`49,400 B`, `HTTP 200` on 2026-12-10) is the Creative Commons Attribution 4.0 International Public License text; the collection readme is `rq0_level1_readme.pdf` |

Practical consequences:

- A commercial product built on Rainfields 3 depth or rate is outside `CC BY-NC 4.0`; use AURA reflectivity
  or a separately licensed Bureau service instead, and say which one was used.
- Mixed figures (Rainfields depth plus AURA reflectivity in one chart) inherit both licences; attribute
  both collections, including the NCI archive and the Bureau as operator.
- Attribution needs the collection, the site ID, and the retrieval date. The Bureau remains the producer
  and NCI the distributor; do not present a mirror as the origin.
- These are the terms visible in the archive on 2026-12-10. Re-read the licence PDF in the catalog before
  publishing anything derived.

## Rain depth versus rain rate

Two numbers with different meanings appear in this archive and in ODIM/HDF5 radar products. Read the
quantity attribute before summing anything.

| Encoding | Attribute | Units | Meaning |
| --- | --- | --- | --- |
| ODIM HDF5 | `what/quantity = "ACRR"` | `mm` | Accumulated rain depth over the product's accumulation window |
| ODIM HDF5 | `what/quantity = "RATE"` | `mm h⁻¹` | Instantaneous rain rate at the volume time |
| CF NetCDF | `precipitation_amount` | `kg m⁻²` (`= mm`) | Accumulated depth |
| CF NetCDF | `precipitation_flux`, `rain_rate`, `lwe_precipitation_rate` | `kg m⁻² s⁻¹` (`= mm s⁻¹`) | Rate |

ODIM (`ACRR`/`RATE`) files store counts and a gain/offset pair, so the field is only metres once unpacked:

```python
import h5py
import numpy as np

with h5py.File(path, "r") as f:
    what = dict(f["dataset1/data1/what"].attrs)
    quantity = what["quantity"].decode()           # "ACRR" / "RATE" / "DBZH" ...
    gain, offset = float(what["gain"][0]), float(what["offset"][0])
    nodata, undetect = float(what["nodata"][0]), float(what["undetect"][0])
    counts = f["dataset1/data1/data"][:]
    valid = (counts != nodata) & (counts != undetect)
    field = np.where(valid, counts * gain + offset, np.nan)
```

- `ACRR` is already a **depth** in `mm`; summing `ACRR` across overlapping windows double-counts. Sum only
  non-overlapping windows, and read `what/startdate`, `what/starttime`, `what/enddate`, `what/endtime` for
  the actual window rather than assuming one scan interval.
- `RATE` is a **rate**; convert with `depth_mm = rate_mm_h * hours` over the interval each scan represents,
  and keep `RATE` unmasked when looking at instantaneous intensity.
- `nodata` and `undetect` are distinct: `undetect` (below detection) is a real zero-rain observation, so
  converting it to `NaN` silently removes clear air from a coverage map. Keep valid zero separate from
  missing throughout.
- CF NetCDF declares the same distinction in `units`, not in the variable name. `kg m⁻² s⁻¹` is a rate;
  `kg m⁻²` is a depth. A `precipitation` variable with `scale_factor = 0.05` and `_FillValue = 0` (the
  Rainfields 3 pattern below) is a depth in `mm`, and code `0` is *no data*, not `0 mm`.

## ACCESS is not a Rainfields route

Rainfields 3 is radar-based quantitative precipitation estimation with gauge adjustment. The Bureau's
**ACCESS** suite is numerical weather prediction and never substitutes for a radar QPE archive:

- ACCESS output is model forecast or analysis on a model grid; Rainfields 3 is an observation-derived
  radar product on a radar-centred grid. A comparison between them is a model-versus-observation check,
  not a re-download of the same quantity.
- The Bureau documents the ACCESS configurations (global deterministic, global ensemble, city/regional,
  and tropical domains) under `bom.gov.au`, and its ACCESS material notes that a later global configuration
  changes the model physics and the ensemble generation relative to `ACCESS-G3`/`GE3` (search result read
  2026-12-10; the pages themselves return `403` to scripts). Treat any given configuration's run dates as
  **Documented** and re-check the Bureau's page before quoting a current status.
- `www.bom.gov.au` returned `HTTP 403` to unauthenticated scripted requests on 2026-12-10, so a run-status
  claim cannot be established by a `curl` check from this skill. Record the Bureau's own page and the date
  it was read, or mark the status unverified.
- NCI's `ob53` project is **BARRA-R2**, a regional reanalysis, and is a third distinct thing again: not
  radar QPE, not ACCESS forecast output.

## Observed Terrey Hills file

Follow the Rainfields archive for site `71` (Sydney, Terrey Hills), year `2022`, and `prcp-m15`. The public catalog listed `71_20220224.prcp-m15.zip` with separate frames and a manifest. The member `71_20220224_120000.prcp-m15.nc` contained a merged gauge and radar accumulation over **11:45–12:00 UTC** on February 24, 2022. [Bureau Terrey Hills site](https://www.bom.gov.au/australia/radar/info/nsw_info.shtml#terrey-hills71) · [NCI dated archive](https://thredds.nci.org.au/thredds/fileServer/rq0/rainfields3/71/2022/prcp-m15/71_20220224.prcp-m15.zip)

The NetCDF `precipitation` variable was a 512 × 512 grid in kg/m², numerically equivalent to mm of liquid water depth. It declared scale `0.05`, offset `-0.05`, and packed fill code `0`. With zero-based indices, row `269`, column `343` had packed code `301` and decoded to **15.0 mm**. Row `256`, column `256` had packed code `1` and decoded to **0.0 mm**. Use the file's coordinate variables and projection to locate cells. The ZIP SHA-256 was `be764717feeb07ecfa6de7468e3a4258859d5aeb2b32ef0fe029c448f861e67c`.

The sample verifies access and decoding for one site and interval. Choose the requested date and product in the catalog. Verify local coverage and the full accumulation window before summing frames.

Re-checked on 2026-12-10: the same URL answers `HTTP 200` with `Content-Length: 6,069,826` and
`Last-Modified: 2022-02-25 14:10:57 GMT`, so the object behind the recorded checksum is still the published
one. `rq0/71/` still lists year directories from `2009` onward, which is the route shape to follow for
another site or date.

## Status of these notes

| Item | Evidence level |
| --- | --- |
| Route matrix (project codes, short forms, catalog titles) | Endpoint checked 2026-12-10: `HTTP 200`/`404` plus the catalog title read from each `catalog.xml` |
| Licence boundary (`CC BY-NC 4.0` vs `CC BY 4.0`) | Endpoint checked 2026-12-10: licence PDF text and the Rainfields Products page |
| Terrey Hills cell values and ZIP checksum | Decoded sample (2022-02-24), preserved; object re-checked 2026-12-10 |
| ODIM `ACRR`/`RATE` decoding snippet | Documented; sample replay on a real ODIM volume is Replay pending |
| ACCESS and BARRA-R2 status | Documented only; the Bureau's pages return `403` to scripts, so run status stays unverified |
