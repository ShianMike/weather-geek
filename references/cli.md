# Weather Geek CLI quick start

Run the commands below from the extracted project folder with Python 3.11 or later. The toolkit is optional for using the Markdown Agent Skills.

```powershell
python skills/weather-data-toolkit/scripts/weather.py radar-sites --country PH --near 10.32 123.98 --within-km 100
python skills/weather-data-toolkit/scripts/weather.py radar-sites --country DE --near 52.52 13.405 --within-km 100
python skills/weather-data-toolkit/scripts/weather.py pagasa-stations --query "Science Garden"
python skills/weather-data-toolkit/scripts/weather.py products --country DE --kind radar
python skills/weather-data-toolkit/scripts/weather.py metar --hours 2 RPLL KSFO
```

The CLI catalog includes 103 radar sites across 29 countries and 51 product entries. `products --kind` accepts `radar`, `station`, `satellite`, `forecast`, `reanalysis`, `sounding`, `alert`, and `hydrology`. Check the producer's inventory for coverage beyond the listed sites. [Catalog details](../skills/weather-data-toolkit/references/providers.md)

The toolkit also reads alerts and sounding data, decodes observation messages, and resolves forecast and reanalysis inputs.

```powershell
python skills/weather-data-toolkit/scripts/weather.py nws-alerts --area TX
python skills/weather-data-toolkit/scripts/weather.py nws-alerts --point 35.22 -97.44
python skills/weather-data-toolkit/scripts/weather.py nws-alerts --file saved_alerts.geojson
python skills/weather-data-toolkit/scripts/weather.py bufkit-parse gfs_kpdx.buf --forecast-hour 3
python skills/weather-data-toolkit/scripts/weather.py metar-rmk --raw "METAR KOUN 121253Z 18006KT 10SM CLR 10/06 A2991 RMK AO2 SLP132 P0002 T10171056"
python skills/weather-data-toolkit/scripts/weather.py era5-info --point 52.52 -97.44 --time 2026-12-10T14:00Z
python skills/weather-data-toolkit/scripts/weather.py geo-vza --point 52.52 13.405
```

`nws-alerts` reads live [api.weather.gov](https://www.weather.gov/documentation/services-web-api) CAP/GeoJSON features with a compliant `User-Agent`, decodes VTEC strings such as `/O.NEW.KAKQ.TO.W.0001.../`, and reports alerts whose `geometry` is null through their UGC zones. `bufkit-parse` decodes GEMPAK-style `.buf` point-forecast soundings, mapping `-9999.00` to null and computing LCL, freezing level, precipitable water, and surface-based CAPE/CIN summaries. `metar-rmk` decodes US remark groups (AO1/AO2, SLP rollover, tenths temperatures, hourly and 3/6/24-hour precipitation, PK WND, RVR, PRESFR/PRESRR). `era5-info` resolves a point on the 0.25-degree ERA5 grid with the cos(latitude) weight and the analysis-ready collection paths, and `geo-vza` ranks the active geostationary imagers by exact spherical viewing zenith angle.

The toolkit also has `grib-idx`, `odim-inspect`, `recon-parse`, `synop-parse`, and `gnss-pwv`. Use `--help` after a command for its arguments. [Saved-file examples and expected values](../skills/weather-data-toolkit/references/samples.md)

Install the decoder requirements in a virtual environment for GOES, NEXRAD, RADOLAN, and ODIM commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r skills/weather-data-toolkit/requirements.txt
.\.venv\Scripts\python.exe skills/weather-data-toolkit/scripts/weather.py --help
```

```bash
python -m venv .venv
.venv/bin/python -m pip install -r skills/weather-data-toolkit/requirements.txt
.venv/bin/python skills/weather-data-toolkit/scripts/weather.py --help
```

The [international CLI examples](../skills/weather-data-toolkit/references/international.md) include DWD downloads, point inspection, and live PAGASA station metadata. The [GOES and NEXRAD replay notes](../skills/weather-data-toolkit/references/samples.md) document the exact archives and expected values.

To run the deterministic toolkit suite, use the same Python environment that you installed the decoder requirements into.

```text
python -B -m unittest discover -s tests -v
```
