# Ocean Wave, Storm Surge, and SST Sources

Verified NOAA GFS-Wave, STOFS-2D-Global, OISST v2.1 CDR, and NHC Storm Surge endpoints and decoded sample checks.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA GFS-Wave (`s3://noaa-gfs-bdp-pds`)** ([GFS AWS Registry](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [Wave Prefix](https://noaa-gfs-bdp-pds.s3.amazonaws.com/?list-type=2&prefix=gfs.20261208/00/wave/gridded/&max-keys=5)) | Global `0.25°` (`1440×721`) & regional (`arctic.9km`, `atlocn`, `epacif`); `HTSGW` (`swh`), `SWELL` (`shts`), `PERPW`, `DIRPW` (`m`, `s`, `deg`) | Anonymous AWS S3 HTTP `Range` via `.idx`; live + AWS archive; U.S. Public Domain | **Decoded** (`global.0p25` & `arctic.9km`) | `arctic.9km` sorts before `global.0p25` in flat prefix queries; mask `missingValue=9999` land/ice cells |
| **NOAA STOFS-2D-Global (`s3://noaa-gestofs-pds`)** ([STOFS AWS Registry](https://registry.opendata.aws/noaa-gestofs/)) | Global ADCIRC tide + surge (`cwl`, `swl`, `htp`, `vel`); 1,687 stations (`points.*.nc`) + regional GRIB2 & full mesh | Anonymous AWS S3; rolling live/recent cycles (`fcst1`/`maxele` mesh up to `12 GB`); U.S. Public Domain | **Decoded** (`points.cwl.nc` & `surf.61.nc`) | Keep `cwl` (combined), `swl` (surge residual), and `htp` (tide) distinct; `zeta` has `datum=None` inline, `_FillValue=-99999.0`, and occasional extreme boundary artifacts |
| **NOAA OISST v2.1 CDR (`noaa-cdr-sea-surface-temp-optimum-interpolation-pds`)** ([OISST Product Page](https://www.ncei.noaa.gov/products/optimum-interpolation-sst) · [Dec 2026 Bucket](https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com/?list-type=2&prefix=data/v2.1/avhrr/202612/&max-keys=5)) | Global `0.25°` (`720×1440`) daily AVHRR-blended `sst`, `anom` (vs `1971–2000`), `ice`, `err` (NetCDF4) | Anonymous AWS S3; daily archive back to Sept 1981; U.S. Public Domain | **Decoded** (`20261205_preliminary.nc`) | Longitudes are **`0.125°..359.875°`** (`0–360`); latest ~2 weeks carry `_preliminary` status (legacy AWS registry slug returned `404` — link `ncei.noaa.gov`) |
| **NOAA NHC Storm Surge Unit** ([NHC Surge Overview](https://www.nhc.noaa.gov/surge/)) | U.S. Atlantic & East/Central Pacific tropical cyclone surge (`P-Surge`, `SLOSH` inundation & MEOW/MOM) | Anonymous HTTPS operational advisories & GIS maps; U.S. Public Domain | **Documented / HTTP 200** | Surge graphics show scenario exceedance envelopes above ground (`ft`), distinct from astronomical MLLW tide |

## Verified Samples (December 8, 2026)

| Source | Exact Checked Key / Range | Size & SHA-256 | Decoded Checks & Sentinels |
| --- | --- | --- | --- |
| NOAA GFS-Wave `global.0p25` | `gfs.20261208/00/wave/gridded/gfswave.t00z.global.0p25.f000.grib2` (`Range: bytes=3051706-3481235` `:HTSGW:`) | `429,530 bytes` (`206`) · `902ab9873b19bcf07f3a81931bb449b038c7e7f1d74a6a71c936bad6a01afda0` | `1440×721`, valid ocean `HTSGW = 0.000`–`12.230 m` (`mv=9999`) |
| NOAA GFS-Wave `arctic.9km` | `.../gfswave.t00z.arctic.9km.f000.grib2` (`:HTSGW:` `1921226-2188703` & `:SWELL:` `3209824-3485523`) | `267,478` (`9e8f99fe...`) & `275,700 bytes` (`8a9ab561...`) | `1006×1006`; `HTSGW` `0.000–8.450 m` (`255,636` pts); `SWELL` (`shts`) `0.050–7.080 m` (`213,696` pts) |
| NOAA STOFS-2D `points.cwl.nc` | `https://noaa-gestofs-pds.s3.amazonaws.com/stofs_2d_glo.20261208/stofs_2d_glo.t00z.points.cwl.nc` | `25,231,796 bytes` · `1cb0317d45e3fbad81f8f4fa43ab3744d7fddf98859a128eabde33ca08a91892` | `1860 × 1687` (`time × station`), `units='m'`, `p0.1=-2.711 m`, `p99.9=+3.736 m`; outliers/sentinels `-99998.800`..`137.242` (`surf.61.nc` `17,129,428 bytes` also verified) |
| NOAA OISST v2.1 CDR | `https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com/data/v2.1/avhrr/202612/oisst-avhrr-v02r01.20261205_preliminary.nc` | `1,555,674 bytes` · `3acdb5f3b4a5b81237d06ccceb4b1f2c9963acf00c5ed23b24bbed758f1d8499` | `(1, 1, 720, 1440)`, `lat=[-89.875, 89.875]`, `lon=[0.125, 359.875]`, `691,150/1,036,800` valid ocean cells, `sst=[-1.80, 32.42] °C`, `anom=[-7.63, 8.18] °C` |

## Hosted replay

- Replay after `python -m pip install -q eccodes netCDF4 numpy`.
- Pending extensions: regional STOFS GRIB2 (`conus.east.cwl.grib2`) byte-range subsetting and finalized OISST CDR vs `_preliminary` diff checks across a 14-day lag boundary. For NOAA RTOFS `1/12°` tripolar `(Y, X)` surface currents, Coral Reef Watch v3.1 `5 km` `DHW` NetCDF4 grids and Virtual Stations, and PSMSL/UHSLC sea-level trends, see [ocean currents and marine heatwaves](../../ocean-currents-and-marine-heatwaves/SKILL.md). For standalone Python GFS-Wave, STOFS-2D `points.cwl.nc`, and OISST recipes, see [wave and surge recipes](wave-surge-recipes.md).
