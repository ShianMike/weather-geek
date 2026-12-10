# Aviation Weather Hazard Sources

Verified NOAA Aviation Weather Center (AWC), IEM aviation archive, and NOAA OSPO VAAC routes.

## Provider Catalog

| Producer & Product | Coverage & Variables | Access, Archive & Reuse Terms | Verification (Dec 8, 2026) | Key Pitfalls |
| --- | --- | --- | --- | --- |
| **NOAA AWC Data API** ([API Docs](https://aviationweather.gov/data/api/) · [TAF](https://aviationweather.gov/api/data/taf?ids=KJFK,KORD&format=json) · [Domestic SIGMET](https://aviationweather.gov/api/data/airsigmet?format=geojson) · [Intl SIGMET](https://aviationweather.gov/api/data/isigmet?format=geojson) · [G-AIRMET](https://aviationweather.gov/api/data/gairmet?format=geojson) · [PIREP](https://aviationweather.gov/api/data/pirep?id=KDEN&distance=200&format=geojson) · `areafcst` · `cwa` · `mis` · retired `windtemp`) | U.S. (`TAF`, `G-AIRMET`, `AIRSIGMET`, `PIREP`, `FA` `areafcst`, `CWA`, `MIS`) & global ICAO FIRs (`TAF`, `ISIGMET`) | Anonymous HTTPS JSON / GeoJSON / ASCII; operational real-time/recent window; U.S. Public Domain | **Decoded** (`taf`, `airsigmet`, `isigmet`, `gairmet`, `pirep`, `areafcst?region=aknorth`, `cwa`) · `mis` `204` · **`windtemp` `400` discontinued** | `gairmet` encodes `base`/`top` as string FLs (`'300'` = `FL300`) while `isigmet`/`airsigmet` encode numeric feet (`15000`); **`windtemp` returns `HTTP 400` citing `SCN26-47` NAM retirement** |
| **IEM Aviation Archives** ([PIREPs](https://mesonet.agron.iastate.edu/request/gis/pireps.php) · [SIGMETs](https://mesonet.agron.iastate.edu/request/gis/awc_sigmets.phtml) · [CWAs](https://mesonet.agron.iastate.edu/request/gis/cwas.phtml)) | U.S. historical shapefiles/CSV archives for PIREPs, SIGMETs, and Center Weather Advisories | Anonymous HTTPS CGI/shapefile downloads; open ISU IEM public archive | **Documented / HTTP 200** | Note exact paths: `pireps.phtml` and `sigmets.php` return `404` (`pireps.php` & `awc_sigmets.phtml` return `200`) |
| **NOAA OSPO VAAC** ([VAAC Portal](https://www.ospo.noaa.gov/Products/atmosphere/vaac/)) | Anchorage & Washington VAAC volcanic ash advisories & dispersion graphics | Anonymous HTTPS bulletins & charts; U.S. Public Domain | **Documented / HTTP 200** | VAAC boundaries cover ash advisories for aviation routing, not quantitative surface ashfall depth |

## Verified Samples (December 8, 2026)

| Endpoint | Exact Checked URL | Size & SHA-256 | Decoded Properties |
| --- | --- | --- | --- |
| AWC `taf` | `https://aviationweather.gov/api/data/taf?ids=KJFK,KORD&format=json` | `3,532 bytes` · `b2ce4e443bc026ecfa6f6e407ff1658d737f69b37a2d791033d7e90c7a9f3fb8` | `2` TAFs (`KJFK`: `issueTime=2026-12-08T11:20:00Z`, `TAF KJFK 081120Z 0812/0918 31012G20KT P6SM SKC...`) |
| AWC `airsigmet` | `https://aviationweather.gov/api/data/airsigmet?format=geojson` | `1,509 bytes` · `c729b73ea20a54da3c9395fae5a05dc80d90748d0460dcc42e6a4059a19ac809` | `2` domestic features (`KKCI SIGMET PAPA 2`, `TURB`, `severity=5`, `altitudeHi2=12000 ft`, `BLW 120`) |
| AWC `isigmet` | `https://aviationweather.gov/api/data/isigmet?format=geojson` | `95,285 bytes` · `c96241fb360e4bb1116eba00f01421544a023dd72c8846f6aa2cf5d9bed7e7ba` | `131` global features (`WAAF UJUNG PANDANG`, `hazard=VA`, `ERUPTION MT SEMERU`, `base=0, top=15000 ft`, `W 15 kt`) |
| AWC `gairmet` | `https://aviationweather.gov/api/data/gairmet?format=geojson` | `33,347 bytes` · `1ce05e89a46872de3a024736b3839e4695affd5dbe903ff88104729c9ef24977` | `48` features (`TANGO` `TURB-HI`, `severity=MOD`, `base='300'`, `top='400'`, valid `15:00Z`) |
| AWC `pirep` | `https://aviationweather.gov/api/data/pirep?id=KDEN&distance=200&format=geojson` | `2,930 bytes` · `17e1da8d6fca16cae1f5eba64853e5b6ccfffa1fff0e6f36272ca351b7417de8` | `7` features (`PUB UA`, `fltlvl=290`, `acType=B737`, `tbInt1=NEG`) |
| AWC `areafcst` / `cwa` / `mis` / `windtemp` (Dec 9, 2026) | `areafcst?region=aknorth` · `cwa?format=geojson` · `mis?format=json` · `windtemp?region=us` | `2,087 B` (`c740acc4329a51f4...`) · `2,247 B` (`592b50886933b541...`) · `0 B (204)` · `241 B (400)` | `FAAK59 PAWU` decoded; `4` active CWA polygons; `mis` empty (`204`); `windtemp` discontinued with NAM (`SCN26-47`) |

## Hosted replay

- Replay using Python standard library `json` and `urllib.request` (pair aerodrome surface weather with `../airport-metar-observations/SKILL.md`).
- **Verified Dec 9, 2026 IEM Historical SIGMET & PIREP CSV export replay (`2026-12-08` 24 h UTC window):**
  - **IEM SIGMETs (`awc_sigmets.php` CSV, `14,390 B`, SHA-256 `41c1e12c6f561be8...`):** **`344` rows** (`NAME,LABEL,TYPE,ISSUE,EXPIRE,PROD_ID,TEXT`, sample `VICTOR 3 C`, `2026-12-08T00:29:00Z..04:25:00Z`, `202612080029-PHFO-WSPA09-SIGPAV`). Check `ISSUE`/`EXPIRE` bounds and exclude rows with unpopulated/cancelled `TEXT` when verifying active advisories.
  - **IEM PIREPs (`pireps.php` CSV, `450,976 B`, SHA-256 `4a6c446d6b228000...`):** **`2,658` rows** (`VALID,URGENT,AIRCRAFT,REPORT,ICING,TURBULENCE,ATRCC,PRODUCT_ID,FL,LAT,LON`, sample `202612080000` `B739` `FL30000` `NEG` `40.1186°, -103.4270°`); verify `FL` is reported in feet (`30000` = `FL300`) vs live AWC GeoJSON string/hundreds-of-feet convention (`290`).
- For HRRR `3 km` FAA Flight Category mapping (`LIFR`/`IFR`/`MVFR`/`VFR`), NBM probabilistic `<152.4`/`<304.8`/`<914.5 m` ceiling exceedance (`88,886` clear-sky sentinel caveat), and GOES-19 L2 cloud height/phase/mask (`ACHAC`/`ACTPC`/`ACMC`), see [cloud cover, fog, and visibility](../../cloud-cover-fog-and-visibility/SKILL.md).
- For standalone Python AWC TAF, `SIGMET`/`G-AIRMET` altitude normalization, `PIREP` reconciliation, and `SCN26-47` / `FXCN06` parsing helpers, see [aviation parsing recipes](aviation-parsing-recipes.md).
