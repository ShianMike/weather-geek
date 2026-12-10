# Archive I access notes

- The Radar Operations Center documents the distinction between raw receiver time series and the radar moments derived from them. NOAA NCEI catalogs Archive I as compressed Time Series event data, with case summaries and an archive format document. [ROC Level I overview](https://www.roc.noaa.gov/level-one-data-types.php) · [NCEI event catalog and format link](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01597)
- Use the Level I event inventory linked from NOAA's NEXRAD product page. An event or hour bundle can contain separate elevation captures. Check the available file list and archive terms before requesting large raw files. [NCEI NEXRAD product and event inventory links](https://www.ncei.noaa.gov/products/radar/next-generation-weather-radar#level-i-event-data)

**Check the request.** For “Reproduce the velocity estimator on a raw I/Q case,” first prove the event has the required site, elevation and capture interval. If the query only returns a native reflectivity or Doppler moment volume, identify it as Level II and explain which receiver sample is still needed.


## Replayable receiver I/Q check (`NCEI C01597`, Dec 9, 2026)

1. **Discover archive holding**: Query the NCEI landing page (`https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc:C01597`, **Endpoint checked** `HTTP 200` on Dec 9, 2026) or NCEI HAS request portal to locate dated Level I time-series orders by WSR-88D site ICAO, UTC date, and VCP (`10-15` min raw I/Q burst volumes are order-fulfilled rather than stored in public `noaa-nexrad-level2`).
2. **Decode & verify receiver fields**: With `pyart` / binary TsArchive readers on an order-fulfilled `.tar`/`.bz2` pulse-pair file, verify:
   - Antenna azimuth/elevation angle tags per pulse (`az_deg`, `el_deg`) and PRF / PRT switching stamps (`us`);
   - In-phase and quadrature (`I`, `Q`) floats in uncalibrated receiver ADU (`mW` reference via radar constant calibration offset `Z_cal`);
   - Saturation flag / clutter-filter bypass bit (`bypass_map`) and exact pulse count (`~64–256` pulses per radial dwell) before computing lag-0 power ($R_0 = I^2 + Q^2$) and lag-1 autocovariance ($R_1$) for velocity/spectrum width.
3. **Limitation**: Keyless bulk HTTP access to raw `C01597` I/Q files is not served from the AWS Level II bucket; request a bounded storm window via NCEI HAS and verify one pulse dwell against time-matched Level II `REF`/`VEL`.

For the full NCEI `C01597` (`DSI-6501`) request workflow, the complex baseband layout per radial dwell, the pulse-pair and dual-pol moment math (`R(0)`, `R(1)`, velocity and Nyquist, spectrum width, `Z_DR`, `rho_HV`, `Phi_DP`), GMAP clutter filtering, and a deterministic synthetic I/Q verification snippet, see [Level I I/Q processing](level-i-iq-processing.md).