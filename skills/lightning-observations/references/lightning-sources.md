# Lightning Observation Sources

Spaceborne geostationary optical imagers and ground-based RF/VLF lightning detection networks.

## Provider Catalog

| Producer & Network | Coverage & Observable | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA GOES-19 / 18 / 16 GLM** (`GLM-L2-LCFA`, [GOES-R](https://www.goes-r.gov/) · [NCEI ABI/GLM](https://www.ncei.noaa.gov/products/goes-terrestrial-weather-abi-glm)) | Americas, eastern Pacific, Atlantic (`~52°S–52°N`); 20 s NetCDF4 optical events, groups, flashes (IC+CG total) | Anonymous AWS S3 (`noaa-goes19`, `noaa-goes18`, `noaa-goes16`); full historical mission archive; U.S. Public Domain | **Decoded** (`G19` NetCDF4) & **Listed** (`G18`) | `flash_area` units are **`m2`** (not `km²`), packed with `_Unsigned='true'`; check `flash_quality_flag` (`0` = good; `1,3,5` = degraded) |
| **EUMETSAT MTG Lightning Imager** (`EO:EUM:DAT:0691`, see [Meteosat skill](../../eumetsat-meteosat-imagery/SKILL.md)) | Europe, Africa, Atlantic `0°` full disk; optical flashes & accumulated products (NetCDF4) | EUMETSAT Data Store / EUMDAC API (`EUMDAC_USER` / `EUMDAC_PW` required); registration required | **Cataloged** (auth pending) | Does not distinguish CG polarity or peak current; access gated behind registered EUMDAC token |
| **WWLLN** ([World Wide Lightning Location Network](https://wwlln.net/)) | Global; VLF ground-based stroke timing & locations (skewed to stronger CG strokes) | University of Washington research/institutional & commercial feeds; restricted redistribution | **Documented / HTTP 200** | Real-time/full stroke archives are non-public; detection efficiency varies geographically with VLF station spacing and stroke energy |
| **EUCLID** ([European Cooperation for Lightning Detection](https://www.euclid.org/)) | Europe; LF/VHF cloud-to-ground & intra-cloud strokes, polarity, peak current (`kA`) | Data requests routed through national EUCLID member NMS/partners (commercial/research terms) | **Documented / HTTP 200** | Unified pan-European stroke archives are not openly downloadable without partner agreement |
| **Vaisala NLDN / AEM ENTLN** | U.S. / Global; LF/VHF IC+CG classification, polarity, peak current (`kA`), height | Commercial subscriptions & curated research archives (e.g., licensed field-campaign subsets) | **Documented** | Proprietary commercial data; verify IC vs. CG filtering and detection-efficiency upgrades across multi-year trends |

## Verified Samples (December 8, 2026)

| Source | Exact Checked Key / Endpoint | Size & SHA-256 | Decoded Checks & Variable Attributes |
| --- | --- | --- | --- |
| GOES-19 `GLM-L2-LCFA` | `https://noaa-goes19.s3.amazonaws.com/GLM-L2-LCFA/2026/342/12/OR_GLM-L2-LCFA_G19_s20263421202000_e20263421202200_c20263421202216.nc` | `230,836 bytes` · `c3c81f261f3f1dbc9424364b5be8e2e6c2cf53d612f3ddd3356ceeb2e025e714` | `G19`, `2026-12-08T12:02:00.0Z`–`12:02:20.0Z`, `8km at nadir`, `6,320` events, `3,288` groups, `122` flashes (`105` `qf=0`, `17` flagged `qf in {1,3,5}`); `flash_energy` `3.285e-15`–`9.318e-12 J`; `sample[0]` `lat=-3.4869`, `lon=-22.2985`, `flash_area=223,561,728.0 m²`, `qf=3` |
| GOES-18 `GLM-L2-LCFA` | `https://noaa-goes18.s3.amazonaws.com/?list-type=2&prefix=GLM-L2-LCFA/2026/342/12/&max-keys=2` | XML listing (2+ keys) | Returned `OR_GLM-L2-LCFA_G18_s20263421200000_e20263421200200_c20263421200219.nc` & `_s20263421200200_...nc` |

## Hosted replay

- Replay GOES-19/18 GLM decoding using `netCDF4` (`netCDF4.Dataset` handles `_Unsigned='true'`, `scale_factor`, and `add_offset` automatically; avoid reading raw integer arrays unless unpacking manually).
- Pending extensions: authenticated EUMDAC retrieval of MTG LI `EO:EUM:DAT:0691` once `EUMDAC_USER` / `EUMDAC_PW` are configured.
