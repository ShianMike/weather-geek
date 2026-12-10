# Tornado track archives, scales, and verified samples

| Agency & dataset | Region & era | Format & scale conventions | Access & key fields |
| --- | --- | --- | --- |
| **NOAA NWS DAT FeatureServer** | United States (~2011–present, active updates) | GeoJSON / EsriJSON REST (`0: Damage Points`, `1: Damage Lines`, `2: Damage Polygons`); EF-scale. | Keyless HTTPS; U.S. public domain. Fields: `wfo`, `event_id`, `efscale`, `efnum`, `stormdate`, `starttime`, `endtime` (epoch ms UTC), `length` (mi), `width` (yd), `maxwind` (mph), `qc`. [DAT Viewer](https://apps.dat.noaa.gov/StormDamage/DamageViewer/) · [DAT FeatureServer](https://services.dat.noaa.gov/arcgis/rest/services/nws_damageassessmenttoolkit/DamageViewer/FeatureServer?f=json) |
| **NOAA SPC WCM & SVRGIS** | United States (1950–present; updated annually) | CSV (`1950-2025_actual_tornadoes.csv`) & Shapefile (`1950-2025-torn-aspath.zip`). **F-scale** before `2007-02-01`; **EF-scale** from `2007-02-01`; `-9` = unknown rating. | Keyless HTTPS; U.S. public domain. Check `sg`/`ns`/`sn` segment flags to avoid double-counting multi-state/county splits. [SPC WCM](https://www.spc.noaa.gov/wcm/) · [SPC SVRGIS](https://www.spc.noaa.gov/gis/svrgis/) |
| **NOAA NCEI Storm Events Database** | United States (1950–present) | `.csv.gz` (`Details` + `Locations`); local time zone `CZ_TIMEZONE`; final official U.S. climatology. | Keyless HTTPS; U.S. public domain. [NCEI Storm Events](https://www.ncei.noaa.gov/stormevents/) |
| **Western University NTP** | Canada (1980–present; intensive since 2017) | ArcGIS Hub / Feature Services / CSV; Canadian EF-scale. | Open research & public access; attribute Northern Tornadoes Project. [Canada NTP](https://www.uwo.ca/ntp/) · [NTP Open Data](https://ntpopendata-westernu.opendata.arcgis.com/) |
| **ESSL ESWD & IF Scale** | Europe | CSV / API / web exports; **International Fujita (IF) Scale** alongside historical F/TORRO entries. | ESSL terms. [ESWD](https://www.eswd.eu/) · [ESSL IF Scale](https://www.essl.org/cms/international-fujita-scale/) |
| **JMA Tornado Database & JEF Scale** | Japan (1961–present) | CSV (`ichiran.csv`, **`cp932` / Shift_JIS** encoding); F-scale pre-April 2016 and **JEF-scale** from April 2016; missing flags `-9999` / `-8888`. | Keyless HTTPS; JMA terms (attribute JMA). [JMA Tornado DB](https://www.data.jma.go.jp/stats/data/bosai/tornado/) · [JMA `ichiran.csv`](https://www.data.jma.go.jp/stats/data/bosai/tornado/data/ichiran.csv) · [JMA JEF Scale](https://www.jma.go.jp/jma/kishou/books/jef/index.html) |

## Verified samples (HTTP checks, December 8, 2026)

| Source checked | Exact sample & provenance | Decoded observations & schema check |
| --- | --- | --- |
| **NWS DAT Layer 1 (`Damage Lines SDE`)** | EF3+ query (`orderByFields=stormdate DESC`, `resultRecordCount=3`, `f=geojson`) | **Sample decoded:** Returned 3 `LineString` tracks: `Ohatchee Tornado` (`wfo="BMX"`, `efscale="EF4"`, `length=71.3`, `width=1760`, `maxwind=180`, `qc="Y"`, `64` vertices, `stormdate=null` with `starttime=1303946880000`); `Appleton-Menasha, WI` (`wfo="GRB"`, `efscale="EF3"`, `stormdate_utc="2026-07-27T16:56:00Z"`, `length=13.1815`, `width=1500`, `maxwind=140`, `qc="Y"`, `100` vertices); `Dix, IL` (`wfo="PAH"`, `efscale="EF3"`, `stormdate_utc="2026-06-21T22:02:00Z"`, `12` vertices). |
| **SPC `1950-2025_actual_tornadoes.csv`** | `9,023,445` bytes, SHA-256 `2b2679ead1920ab96eaa390baeb41aeeaeef49d067f613dfcc5e233403b82d76` | **Sample decoded:** **73,458** rows spanning **1950–2025**: `49,317` rows in F-scale era (`< 2007-02-01`), `24,141` rows in EF-scale era (`>= 2007-02-01`), and `1,546` rows with unknown magnitude `mag="-9"` (including last row `2025-09-09` in `CO`). |
| **JMA `ichiran.csv`** | `1,111,890` bytes, SHA-256 `bd9b5ec4689c47a01a890f360a2f20856e8e89de5049a8ca0dd9fbf2f42b26ca` | **Sample decoded:** Valid **`cp932`** encoding (`2,918` lines including header); spans `1961-01-24` (`1961012401`, Kagoshima) to `2026-12-03` (`2026120301`, Katagami, Akita, `35 m/s` wind), preserving `-9999` and `-8888` missing flags. |

### Hosted replay

Query NWS DAT Layer 1 (`f=geojson`), parse `1950-2025_actual_tornadoes.csv` while filtering `mag == "-9"` and splitting on `2007-02-01`, and decode JMA `ichiran.csv` with `encoding="cp932"`. For standalone Python DAT, SPC, and `cp932` JMA parser helpers, see [tornado survey recipes](tornado-survey-recipes.md).
