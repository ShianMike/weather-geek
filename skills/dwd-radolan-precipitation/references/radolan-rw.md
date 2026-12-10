# RW archive check

Operational files and recent daily bundles have separate retention windows. In an archive, use the exact named member and check its actual interval. The nominal end time in the member name can help locate the file. [DWD RW archive](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/)

### Frankfurt (Oder) case

In the object ending at **09:30 UTC on December 8, 2026**, the cell containing **52.34° N, 14.55° E** reported **0.5 mm** for **08:30–09:30 UTC**. The packed code was `5` and gain was `0.1` with zero offset. Its zero-based row and column were `431, 866`. A Berlin point returned below detection, and cell `0, 0` returned no data. The input SHA-256 was `e6696c5f164c6525a47ad36788350c49a62231ddab695c8377a28d4d2ce3d8be`. [DWD timestamped source](https://opendata.dwd.de/weather/radar/radolan/rw/raa01-rw_10000-2612080930-dwd---bin.hdf5)

To reproduce the same location for a different date, use that date's matching interval and projection metadata from the new file. A December 1 example was available as `raa01-rw_10000-2612010930-dwd---bin.hdf5` in the daily archive. At the same point it reported below detection. [DWD December 1 archive](https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/RW-hdf5-261201.tar.gz)

For the binary RADOLAN container of the same products (`RY`, `RW`, `SF`, `RADKLIM`) — ASCII header, `uint16` flag bits, sentinels, grid sizes, and proj string — see [RADOLAN binary decoding](radolan-binary-decoding.md).
