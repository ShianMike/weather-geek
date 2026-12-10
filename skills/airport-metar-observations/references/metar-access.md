# METAR access and checks

Use the Aviation Weather Center documentation to build a supported station-filtered request. Keep queries narrow and follow its usage limits. For example, request recent reports for Manila using station `RPLL` and compare the structured output with the raw observation. Use NCEI or the relevant national archive for historic airport observations and check which report fields it preserves. [AWC Data API](https://aviationweather.gov/data/api/) · [AWC product definitions](https://aviationweather.gov/help/data/) · [NOAA Global Hourly](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database)

### Interpretation checks

- Wind direction and speed carry an encoding and unit. Preserve `VRB` when the report specifies variable direction, and keep directional variation groups when relevant.
- Carry visibility qualifiers into the answer. A report of at least a threshold describes a bound. Identify the source units before converting.
- Distinguish the altimeter setting from station pressure. Preserve the pressure convention used by the report or the declared units of a provider-normalized field.

For “What was the latest METAR at Manila?”, return the most recent actual METAR observation time in the retrieved reports and its source. If a newer SPECI is relevant to the question, identify it separately. Keep the retrieval timestamp separate.

The `RMK` section that follows these body groups (automation type, sea-level pressure, exact tenths temperatures, precipitation totals, peak wind, wind shift, RVR, lightning, tornado) has its own group reference, checked retrieval endpoints for AWC, IEM, and NCEI ISD, and a dependency-free parser in [METAR RMK decoding](metar-rmk-decoding.md).
