# IMERG source routes and checks

- Start with NASA's IMERG pages for run definitions, supported formats, and access through the appropriate archive or Earthdata service. Check which run and version are available for the requested dates. [NASA IMERG](https://gpm.nasa.gov/data/imerg) · [NASA precipitation data directory](https://gpm.nasa.gov/data/directory)
- The technical documentation and FAQ explain retrieval inputs, processing differences, and variable definitions. Keep provenance for the selected field, including any gauge adjustment, quality field, or precipitation source indicator relevant to the analysis. [NASA IMERG V07 technical documentation](https://gpm.nasa.gov/resources/documents/imerg-v07-technical-documentation) · [NASA V07 FAQ](https://gpm.nasa.gov/sites/default/files/2025-02/FAQ%20for%20IMERG%20V07%20Applications%20Users_202502.pdf)
- NASA's half-hourly guidance describes using the reported rate as representative of the half hour. Summaries and alternative formats can carry different units. [NASA Earthdata half-hourly accumulation guidance](https://forum.earthdata.nasa.gov/viewtopic.php?p=22980&t=6810)

## One-hour example

Rates of **6 mm/h** for 12:00–12:30 UTC and **2 mm/h** for 12:30–13:00 UTC yield estimated depths of **3 mm** and **1 mm**, or **4 mm** for the hour. If the second interval is missing, report that only the first half hour contributed **3 mm** and leave the full-hour result incomplete. A valid zero rate in the second interval would support a **3 mm** total over the entire hour.

## Verified GPM, GSMaP & regional African precipitation checks (December 9, 2026)

| Source / Product | Route & Auth Status | Verified Dec 9, 2026 Checks & Format Pitfalls |
| --- | --- | --- |
| **NASA GPM IMERG V07 & DPR (`2ADPR`)** | [GES DISC OPeNDAP `GPM_3IMERGHH.07`](https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGHH.07/contents.html) (`HTTP 200` dir); [PPS `jsimpsonhttps`](https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/early/) (`HTTP 401`, requires PPS/Earthdata login) | `Endpoint checked` Dec 9. Data granule downloads require free NASA Earthdata / PPS credentials; preserve run (`Early`/`Late`/`Final`), half-hour averaging interval, `HQprecipitation`/`precipitation` (`mm hr⁻¹`), `precipRateNearSurface` surface clutter bin (DPR), and quality flags. |
| **JAXA GSMaP (`Standard` / `NRT` / `Now`)** | [JAXA GSMaP Portal](https://sharaku.eorc.jaxa.jp/GSMaP/) & [G-Portal Format Spec](https://gportal.jaxa.jp/gpr/assets/mng_upload/GPM/GPM_GSMaP_Product_Format_Description_en.pdf) (`HTTP 200`, `1,072,891 B`) | `Documented / Endpoint checked` Dec 9. Free G-Portal registration required for SFTP/HTTPS downloads; record run version (`v8`), latency (`NRT ~4 h` vs `Standard ~3 days`), and gauge calibration flag. |
| **NOAA CPC ARC2 (Africa Daily 0.1°)** | [`ftp.cpc.ncep.noaa.gov` / HTTPS `africa_arc.20261208.tif.zip`](https://ftp.cpc.ncep.noaa.gov/fews/fewsdata/africa/arc2/geotiff/) (Keyless, U.S. public domain) | **Decoded** (`210,645 B`, SHA-256 `39cb84dae44319c7...`): `EPSG:4035` (`-20.05..55.05°E`, `-40.05..40.05°N`), `(801, 751)`, `nodata=None` in GeoTIFF tag, `601,551` valid pixels, `max = 135.00 mm`. |
| **Reading / TAMSAT v3.1 (Africa Daily ~4 km)** | [`gws-access.jasmin.ac.uk/public/tamsat/rfe/data/v3.1/daily/`](https://gws-access.jasmin.ac.uk/public/tamsat/rfe/data/v3.1/daily/) (Keyless, **CC BY 4.0**) | **Decoded** `rfe2026_12_05.v3.1.nc` (`1,338,291 B`, SHA-256 `5e23fbfb73e68e1d...`): `(1, 1974, 1894)` `mm`, `_FillValue = -9999.0` masks ocean (`1,650,303` cells) cleanly from `2,088,453` valid land pixels (`max = 62.10 mm`). Also see [ICPAC Data Center](https://www.icpac.net/data-center/) (`HTTP 200`). |

See also [IMERG and regional precipitation Python recipes](imerg-recipes.md).
