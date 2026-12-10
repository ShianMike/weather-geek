---
name: tropical-cyclone-aircraft-recon
description: Find, decode, and verify in-situ tropical cyclone reconnaissance from the NOAA WP-3D / G-IV and USAF 53rd WRS Hurricane Hunters. Use for HDOB high-density 30-second flight-level and SFMR observations (URNT15/URPN15), Vortex Data Message center fixes (URNT12/URPN12), RECCO coded observations (URNT11), TEMP DROP dropsondes (UZNT13/UZPN13), D-value sea-level-pressure extrapolation, and Franklin et al. (2003) flight-level-to-surface wind reduction factors.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Tropical cyclone aircraft reconnaissance

## When to Use

Use this skill when a request needs direct aircraft observations of a tropical cyclone: a center fix and minimum sea-level pressure, flight-level or SFMR surface winds, a dropsonde profile in the core, the observed intensity trend during a mission, or a comparison of recon data against advisories or best track. Resolve storm identity and advisory context with [tropical cyclone tracks](../tropical-cyclone-tracks/SKILL.md) and the issuing-agency text products in [NWS text products and discussions](../nws-text-products-and-discussions/SKILL.md). For model or satellite profiles that are not aircraft observations, use [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md) or [satellite microwave and RO soundings](../satellite-microwave-and-ro-soundings/SKILL.md) instead.

## Required Inputs

- Storm identity: basin, agency storm ID or name, and the date-time range of the mission.
- The product that answers the question: `HDOB` for 30-second flight-track wind, thermodynamic, and SFMR data; `VDM` for the discrete center fix; `RECCO` for the coded leg observation; `TEMP DROP` for a dropsonde profile.
- The access route: live NHC text or FTP, the NHC recon archive, the IEM AFOS archive, or the NOAA HRD dropsonde archive. See [Recon sources and formats](references/recon-sources-and-formats.md).
- For wind interpretation: the flight level (for example 700 mb or 850 mb) and whether the winds are flight-level, SFMR surface, or dropsonde layer-mean values. See [Recon decoding and diagnostics](references/recon-decoding-and-diagnostics.md).

## Procedure

1. Resolve the mission. Match the storm and date range to mission identifiers such as `AF306 2808A` (USAF 53rd WRS `WC-130J`) or `NOAA2 1218A` (NOAA WP-3D) and `NOAA49` (G-IV). Mission identifiers, ob numbering, and storm name appear in the product headers and in the `HDOB`, `VDM`, and dropsonde `61616` groups.
2. Fetch the documented product by WMO header or NHC text-page code: `URNT15`/`URPN15` (`HDOB`), `URNT12`/`URPN12` (`VDM`), `URNT11` (`RECCO`), `UZNT13`/`UZPN13` (`TEMP DROP`). Prefer the NHC recon archive or IEM AFOS for historical times and the live NHC pages during an active mission.
3. Decode with the format rules in [Recon decoding and diagnostics](references/recon-decoding-and-diagnostics.md). Preserve the missing sentinels (`999` in `HDOB`, `NA` and `/` fillers in `VDM`, `RECCO`, and TEMP DROP groups) and the two-digit quality flags. Use the parsers there for `HDOB` and the 2018-format `VDM`.
4. Convert flight-level winds to surface winds explicitly. Apply the Franklin et al. (2003) eyewall reduction factors (0.90 at 700 hPa, 0.80 at 850 hPa, 0.75 at 925 hPa, 0.85 at 1,000 ft) or the dropsonde layer-mean methods (`WL150`, `MBL500`), and state which was used. Treat SFMR winds with the heavy-rain and shallow-water caveats before quoting them as intensity.
5. Record provenance for each value: product, mission and ob number, fix or observation time in UTC, position, flight level, and the evidence level reached for the route.

## Output and Verification

- Report center fixes with position, time, extrapolated minimum sea-level pressure, and the inbound/outbound flight-level and surface wind maxima with their bearing, range, and time from the `VDM`.
- Report `HDOB` statistics (peak 30-second and 10-second flight-level wind, peak SFMR wind, maximum extrapolated surface pressure fall) with the averaging interval stated, since `HDOB` meteorological values are 30-second averages and the `MMM`/`KKK` peaks are 10-second maxima.
- Verify one decoded record against the raw message text: one `HDOB` line (time, position, pressure, wind), one `VDM` field pair (for example fix time and minimum pressure), or one dropsonde level. Check the quality flags and missing sentinels carried through the transform.
- Compare the recon fix against the nearest advisory or best-track entry, preserving each record's own valid time and wind-averaging convention. Label any flight-level-to-surface conversion with its reduction factor and source.

## Realistic Example

During an active Atlantic mission, decode the latest `VDM` (`URNT12 KNHC`) for a 700-mb center fix: fix time 22:47:30Z, center 29.79 N 086.76 W, minimum 700-mb height 2,861 m, extrapolated MSLP 972 mb, maximum inbound flight-level wind 91 kt, maximum outbound flight-level wind 73 kt at 185 deg / 33 nm. Estimate the surface wind from the 91-kt 700-mb inbound maximum as 0.90 x 91 = 82 kt, then cross-check against the inbound SFMR maxima in the matching `HDOB` and the mission's `RECCO` observations. [Recon sources and formats](references/recon-sources-and-formats.md) · [Recon decoding and diagnostics](references/recon-decoding-and-diagnostics.md)

## Material Limitations

- Reconnaissance covers only the Atlantic, Gulf, Caribbean, and eastern/central Pacific basins tasked to NHC; other basins rely on satellite, radar, or coastal observations.
- A flight samples the storm at one level along one track at one time; a 30-second wind or a single dropsonde is not a storm-wide maximum. Layer-mean winds (`WL150`, `MBL500`) reduce but do not remove sampling error.
- Flight-level reduction factors are mean eyewall values from Franklin et al. (2003); individual storms deviate, and the high-altitude (G-IV) eyewall factor of about 0.93 is recorded from NHC practice with its primary source still pending a hosted check.
- SFMR wind retrievals degrade in heavy rain and over shallow water or land, and the current wind algorithm has a documented upward bias at very high wind speeds; do not quote peak SFMR values without these caveats.
- Live access checks from this session were refused by several hosts (`www.nhc.noaa.gov`, `api.weather.gov`, `aoml.noaa.gov`); those routes are documented but not endpoint-checked here. See the hosted-verification items in the references.
