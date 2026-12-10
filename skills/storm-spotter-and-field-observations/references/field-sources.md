# Storm spotter, crowdsourced, and field archive sources

| Network / archive | Observation class | Access & authentication | Reuse terms & caveats |
| --- | --- | --- | --- |
| **NWS SKYWARN (via NWS API & IEM LSR)** | Trained spotter reports relayed through NWS WFO LSRs | Keyless HTTP GET (`User-Agent` required for `api.weather.gov`); inspect `SOURCE` and `REMARKS` fields. | U.S. public domain once issued in NWS LSR bulletins. [NWS SKYWARN](https://www.weather.gov/skywarn) · [NWS LSR feed](https://api.weather.gov/products/types/LSR) |
| **NOAA NSSL / OU mPING** | Crowdsourced mobile app reports (rain, freezing rain, sleet, snow, hail, wind damage, tornadoes) | Public docs & `/mping/api/v2/category`; `/mping/api/v2/reports` requires authorized API key (**HTTP 401** unauthenticated). | Research/operational access via OU/NSSL approval; eyewitness/crowdsourced quality varies. [NSSL mPING](https://mping.nssl.noaa.gov/) · [OU mPING API docs](https://mping.ou.edu/api/) · [Query Reports guide](https://mping.ou.edu/api/api/reports/get.html) |
| **Spotter Network** | Trained spotter/chaser GPS beacons & storm reports | Registration/application key required for live spotter feeds. | Subject to Spotter Network terms and privacy limits; never redistribute private locations. [Spotter Network](https://www.spotternetwork.org/) |
| **CoCoRaHS** | Daily volunteer manual 4-inch rain, hail-pad, and snow reports | Web export/API & automated ingestion into NWS LSRs (e.g., `Data Provider: CoCoRaHS`). | Volunteer network; standard observation time is ~07:00 local time unless noted as significant-weather report. [CoCoRaHS](https://www.cocorahs.org/) |
| **ESSL EWOB** | European crowdsourced thunderstorm & hail observations | EWOB portal & app; feeds ESSL verification workflows alongside ESWD. | ESSL terms; unverified crowd submissions require QC cross-checks. [ESSL EWOB](https://www.essl.org/cms/european-weather-observer/) |
| **NCAR EOL Field Data Archive**, **NOAA NSSL Projects**, & **CSWR / DOW** | Calibrated campaign datasets: mobile radars (DOW), mobile mesonets, dropsondes, soundings | Search by campaign name/date/instrument on NCAR EOL (open/registered research download per dataset); use [mobile research radars](../../mobile-research-radars-raxpol-dow/SKILL.md) to decode and display CfRadial/DORADE radar scans. | Campaign-specific DOIs and data policies (typically open academic reuse with citation). [NCAR EOL Archive](https://data.eol.ucar.edu/) · [NOAA NSSL Projects](https://www.nssl.noaa.gov/projects/) · [CSWR](https://www.cswr.org/) |

## Verified checks (HTTP probes, December 8, 2026)

| Resource | Verification status | Observed output & details |
| --- | --- | --- |
| **NWS API `/products/types/LSR`** | **Endpoint & sample checked** | Listed **1,172** recent LSR products; latest sample `https://api.weather.gov/products/1de1713e-1f7f-4a43-817a-715241ff1302` (`KTFX`, `2026-12-08T09:57:00+00:00`) preserved `SOURCE=Mesonet`, site `MTBWG`, `Data Provider: Synoptic (MT DOT)`. |
| **IEM LSR CoCoRaHS integration** | **Sample checked** | Live IEM LSR sample (`202612071906-KABQ-NWUS55-LSRABQ`) preserved `source="CoCoRaHS"`, `Observation Site ID: NM-BR-459`, `1.0 Inch` snow. |
| **mPING API v2** | **Endpoint checked** | `/mping/api/v2/category` returned **HTTP 200** (`count=11` categories); `/mping/api/v2/reports` returned **HTTP 401** (confirming token requirement). Note trailing slash `/reports/` returns 404. |
| **NCAR EOL & CSWR** | **Endpoint checked / gap noted** | `https://data.eol.ucar.edu/` returned **HTTP 200**; `https://www.cswr.org/` returned **HTTP 200** locally on Windows (failed `ERR`), while `https://farmfacility.org/` failed automated connection checks. |

### Hosted replay

Query `https://api.weather.gov/products/types/LSR` (`Accept: application/geo+json`, descriptive `User-Agent`), inspect `productText` `SOURCE` fields, and verify mPING category discovery at `/mping/api/v2/category`. For standalone CoCoRaHS/IEM/EOL parsing and deduplication helpers, see [field parser recipes](field-parser-recipes.md).
