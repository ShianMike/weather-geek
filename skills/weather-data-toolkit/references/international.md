# International weather workflows

Run these commands from the skill directory. The catalog and station lookup use Python 3.11's standard library. Install `requirements.txt` for DWD acquisition and decoding.

## Radar sites near a point

```powershell
python scripts/weather.py radar-sites --country PH --near 10.32 123.98 --within-km 100
python scripts/weather.py radar-sites --country DE --near 52.52 13.405 --within-km 100
```

Coordinates are decimal degrees in latitude, longitude order. Distance is an approximate great-circle measurement from the supplied point to each cataloged site. With no radius, the command ranks every matching entry. The German entries include the DWD site code and separately reported WMO identifiers. Their coordinates and antenna elevations come from a dated inventory. Check live coverage, availability, and beam height for the selected product and time. [DWD radar site inventory](https://www.dwd.de/DE/derdwd/messnetz/atmosphaerenbeobachtung/_functions/Teasergroup/Koordinaten_Radarstandorte_Windprofiler.pdf?__blob=publicationFile&v=3#page=1)

## Philippine station metadata

```powershell
python scripts/weather.py pagasa-stations --query "Science Garden"
python scripts/weather.py pagasa-stations --wigos-id 0-20000-0-98430
```

The command reads the live PAGASA WIS2 feature collection. Search matches words in station names and IDs, and an exact WIGOS ID retrieves one record. An empty result means the collection returned no matching entry. Queryless lookup lists records in that collection. Station elevation comes from the source coordinate when present. The provider reports barometer height separately. Preserve both fields and direct requests for actual measurements to the published observation topic or product. [PAGASA WIS2 station collection](https://wis.pagasa.dost.gov.ph/oapi/collections/stations/items?f=html) · [PAGASA SYNOP dataset record](https://wis2-gdc.weather.gc.ca/collections/wis2-discovery-metadata/items/urn%3Awmo%3Amd%3Aph-pagasa%3Acore.surface-based-observations.synop?f=html)

## DWD RADOLAN RW

The operational feed provides gauge-adjusted, rolling one-hour precipitation grids. This reader supports DWD's ODIM_H5/V2_3 RW composites containing the ACRR quantity. The operational feed and recent daily archives have their own retention windows. [DWD rolling RW feed](https://opendata.dwd.de/weather/radar/radolan/rw/) · [DWD recent HDF5 archives](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/) · [ODIM HDF5 specification](https://www.eumetnet.eu/wp-content/uploads/2019/01/ODIM_H5_v23.pdf)

```powershell
python scripts/weather.py radolan-fetch --output rw.hdf5
python scripts/weather.py radolan-pixel rw.hdf5 --point 52.34 14.55
python scripts/weather.py radolan-pixel rw.hdf5 --cell 431 866
```

- The fetch command selects the newest timestamped object listed by DWD. Supply `--at 2026-12-08T09:30Z` to select that exact end time while the object is retained. A missing object can mean the time is outside the feed or has yet to be published. Use a new output path on a filesystem that supports hard links so the verified file can be published without replacing an existing file.
- If an exact-time object is absent from the operational feed, the fetch command checks DWD's daily archive for the requested date and reads the exact HDF5 member. Keep the receipt's source URL, archive member when supplied, SHA-256, and accumulation start and end. Use the actual end time to assess freshness. The time in the filename represents the accumulation end.
- `--point` uses the file's projection to select the containing cell. `--cell` takes zero-based row and column. Rows run north to south. Latitude and longitude in the result locate the cell center. A valid value is precipitation **depth in millimeters over the recorded hour**.
- `below_detection`, `no_data`, and `outside_grid` have null depth and distinct meanings. A point inside the rectangular grid may still have no data. Preserve a valid decoded zero when present.

### Verified examples

- The DWD object ending at **09:30 UTC on December 8, 2026** contained **0.5 mm** at the cell containing `52.34, 14.55` near Frankfurt (Oder), for the interval **08:30–09:30 UTC**. The raw code was `5`, the gain was `0.1`, and the cell was row `431`, column `866`. The Berlin sample returned `below_detection`, and cell `0,0` returned `no_data`. The 94,732-byte file had SHA-256 `e6696c5f164c6525a47ad36788350c49a62231ddab695c8377a28d4d2ce3d8be`. [DWD timestamped object](https://opendata.dwd.de/weather/radar/radolan/rw/raa01-rw_10000-2612080930-dwd---bin.hdf5)
- For **09:30 UTC on December 1, 2026**, the CLI retrieved the member `raa01-rw_10000-2612010930-dwd---bin.hdf5` from the daily archive. Its SHA-256 was `3554450c57507c03797a6750cdd6eb52838eb42cb10c278d4a887f4c47aca3c5`. The same point returned `below_detection`. [DWD daily archive](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/RW-hdf5-261201.tar.gz)
