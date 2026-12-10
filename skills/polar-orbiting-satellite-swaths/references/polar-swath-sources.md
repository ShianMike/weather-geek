# Polar-Orbiting Satellite Swath Sources

Verified NOAA JPSS VIIRS AWS NODD buckets, geolocation pairing rules, NASA GIBS WMTS, NOAA ASCAT, and EUMETSAT Metop routes.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA JPSS VIIRS (`NOAA-21` / `NOAA-20`)** ([JPSS AWS Registry](https://registry.opendata.aws/noaa-jpss/) · [Product List](https://star.nesdis.noaa.gov/jpss/JPSS_products.php)) | Global 375 m I-band (`I1–I5`), 750 m M-band & DNB SDR radiances/BT + `GITCO`/`GDNBO` geolocation (HDF5) | Anonymous AWS S3 (`noaa-nesdis-n21-pds`, `noaa-nesdis-n20-pds`); multi-year archive; U.S. Public Domain | **Decoded** (`j02` `SVI05` + `GITCO`) | Match SDR & GEO on `d..._t..._e..._b...` (creation `_c...` differs); mask `uint16 >= 65528` (12.88% bow-tie deletion/fill); handle ±180° antimeridian |
| **NASA GIBS & Worldview** ([GIBS API Docs](https://nasa-gibs.github.io/gibs-api-docs/) · [Worldview](https://worldview.earthdata.nasa.gov/)) | Global WMTS/WMS TrueColor, IR, fire & polar mosaics (`MODIS`, `VIIRS`, `GPM`) | Anonymous HTTPS OGC WMTS/WMS; multi-year daily/sub-daily browse tiles; NASA Open Data | **Documented / HTTP 200** | Rendered RGB/indexed imagery tiles, NOT calibrated physical Level-1B radiances or BT grids |
| **NOAA NESDIS ASCAT Winds** ([ASCAT Data Page](https://manati.star.nesdis.noaa.gov/datasets/ASCATData.php)) | Global ocean 10 m vector wind speed & direction on 12.5 km / 25 km Metop swaths | Anonymous HTTPS NetCDF/BUFR & browse maps; U.S. / EUMETSAT Open Policy | **Documented / HTTP 200** | Rain-contamination flags invalidate scatterometer Ku/C-band winds in heavy tropical convection |
| **EUMETSAT Metop (`Metop-B/C`)** ([Metop Instruments](https://www.eumetsat.int/metop-instruments) · [Data Store](https://data.eumetsat.int/)) | Global polar AVHRR imagery, IASI infrared soundings, MHS, ASCAT | EUMDAC / Data Store API (free EUMETSAT Portal registration required) | **Documented / HTTP 200** | Requires EUMDAC token; pair Level-1B granules with instrument quality arrays |

## Verified Samples (December 8, 2026)

| File / Prefix | Exact Checked AWS S3 URL | Size & SHA-256 | Decoded Checks & Calibration |
| --- | --- | --- | --- |
| NOAA-21 VIIRS I5 SDR | `https://noaa-nesdis-n21-pds.s3.amazonaws.com/VIIRS-I5-SDR/2026/12/08/SVI05_j02_d20261208_t0001119_e0002366_b21121_c20261208002402274000_oebc_ops.h5` | `25,041,871 bytes` · `1a239858f6d81eb293f6eb5b3225a2a73f26ba77e2acb5667668e32d4978b54a` | `(1536, 6400)` `uint16`; `BrightnessTemperatureFactors = [0.0035100034438073635, 150.0]`; `1,265,664/9,830,400` (`12.88%`) fill `>= 65528`; valid BT `216.51`–`277.32 K` |
| NOAA-21 VIIRS `GITCO` | `https://noaa-nesdis-n21-pds.s3.amazonaws.com/VIIRS-IMG-GEO-TC/2026/12/08/GITCO_j02_d20261208_t0001119_e0002366_b21121_c20261208002144545000_oebc_ops.h5` | `93,591,623 bytes` · `c6d26c335397945a6d3bbe136b64870fa5526bbbeac8459361974e474b8b9f41` | Matched `d20261208_t0001119_e0002366_b21121`; `lat=[48.851°, 60.661°]`, `lon=[-180.000°, 180.000°]` across Bering antimeridian |
| NOAA-20 VIIRS Listing & Day/Night Band (`DNB`) | `https://noaa-nesdis-n20-pds.s3.amazonaws.com/?list-type=2&prefix=VIIRS-I5-SDR/2026/12/08/&max-keys=3` & `VIIRS-DNB-SDR/2026/12/08/SVDNB_j01_d20261208_t0001134_e0002361_b46913_c20261208002818035000_oebc_ops.h5` (+ `GDNBO_j01`) | `10,365,993 B` (DNB) · `cfe9850887b98fd7...` | **Decoded** Dec 9: `(768, 4064)` paired on `d..._t..._e..._b46913`; `lat[0,0]=-26.235°, lon[0,0]=2.491°`; `65,024` fill pixels masked, valid radiance `-1.500e-09..7.923e-07`, `QF1` unique flags `[0, 2, 65]`. |
| **EUMETSAT ASCAT Coastal (`OAS025`), Metop-SG, & ESA EarthCARE** | [OS `OAS025`](https://api.eumetsat.int/data/search-products/1.0.0/os?pi=EO:EUM:DAT:METOP:OAS025&count=2) (`200`), [Metop-SG Browse](https://api.eumetsat.int/data/browse/1.0.0/collections?q=Metop-SG&format=json) (`200`, links `EO:EUM:DAT:0959`), [CoastWatch ASCAT search](https://coastwatch.pfeg.noaa.gov/erddap/search/index.json?page=1&itemsPerPage=5&searchFor=ASCAT+coastal) (`200`), [ESA EarthCARE](https://www.esa.int/Applications/Observing_the_Earth/FutureEO/EarthCARE) (`200`) | `32,828 B` (OS) · `80,873 B` (Browse) · `197,813 B` (EarthCARE) | **Endpoint checked** Dec 9 (`OASW012` returned `HTTP 404` — active EUMETSAT coastal 12.5 km ASCAT collection is **`EO:EUM:DAT:METOP:OAS025`**; EUMETSAT operational downloads require Portal credentials, and CoastWatch ERDDAP dataset-level CSV query raised a non-JSON parse error). |

## Hosted replay

- Replay after `python -m pip install -q h5py numpy`. Note `GITCO` files are ~94 MB, so stream cleanly and delete scratch HDF5 files after inspecting swaths.
- **Wave 12 microwave, GNSS-RO & blended ocean wind workflows verified:** Decoded NOAA-21 `ATMS-SDR` (`SATMS_j02` + `GATMO_j02` `(12, 96, 22)`), NOAA-21 `NUCAPS-EDR` (`120 × 100` `2D` `Pressure`), UCAR CDAAC `COSMIC-2` `wetPf2_nrt_2026_341.tar.gz`, NCEI Blended Seawinds v2.0 (`2024-09-10`), and NOAA CoastWatch `noaacwBlendedWinds6hr` (`2026-10-29T18:00Z`) — see [satellite microwave and RO soundings](../../satellite-microwave-and-ro-soundings/SKILL.md).
- **Dec 9 updates:** **VIIRS DNB + `GDNBO`** and **`GRIDDED_VIIRS_LST_D`** (see [satellite fire, LST, and AOD](../../satellite-fire-lst-and-aod/SKILL.md)) are now verified **Decoded**; ASCAT coastal downloads via EUMETSAT (`EO:EUM:DAT:METOP:OAS025`), Metop-SG (`EO:EUM:DAT:0959`), and ESA EarthCARE remain `Endpoint checked` pending authenticated data retrieval.

See also: [polar swath Python recipes](polar-swath-recipes.md).
