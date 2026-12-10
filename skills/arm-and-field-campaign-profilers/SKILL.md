---
name: arm-and-field-campaign-profilers
description: Retrieve and decode boundary-layer and campaign profiling observations from DOE Atmospheric Radiation Measurement (ARM) sites and NCAR EOL field-campaign platforms, including ARM datastream naming and qc_ NetCDF bitmask filtering, mobile mesonet heading-corrected storm-relative winds, StickNets, Parsivel² and 2DVD disdrometer moments (Z, R, D0, Nw), 915/449 MHz radar wind profilers with RASS, Doppler lidar DLVAD winds, AERI T/q retrievals with degrees of freedom for signal, and research UAS profiles. Use when a request needs sub-hourly vertical structure, disdrometer drop spectra, or quality-flagged mobile/field campaign surface data.
metadata:
  source: self
  source_type: self
  risk: safe
---

# ARM and Field Campaign Profilers

## Overview

Fixed operational soundings and airport stations miss the boundary layer that field campaigns exist to sample. Two archives dominate this work: the DOE **Atmospheric Radiation Measurement** (`ARM`) program, which operates fixed and mobile climate-research facilities whose NetCDF datastreams carry their own `qc_` bitmask convention, and the **NCAR Earth Observing Laboratory** (`EOL`) archive, which holds the instrument-level output of campaigns such as **PECAN**, **VORTEX2**, **VORTEX-SE**, **PERiLS**, **RELAMPAGO**, and **TORUS**. Both deliver rich sub-hourly profiles in a form that is easy to read and easy to mis-parse: ARM quality flags are bitmasks rather than booleans, campaign wind observations are platform-relative, and a disdrometer bins diameters instead of reporting moments. Use [upper-air sounding analysis](../upper-air-sounding-analysis/SKILL.md) for radiosondes, [boundary layer and wind energy](../boundary-layer-and-wind-energy/SKILL.md) for operational profiler networks, [mobile research radars](../mobile-research-radars-raxpol-dow/SKILL.md) for campaign radar volumes that share the same archive, and [regional mesonets and PWS QC](../regional-mesonets-and-pws-qc/SKILL.md) for dense surface networks.

## When to Use

- The request needs a vertical profile of temperature, humidity, or wind at a fixed ARM site (**SGP** Southern Great Plains near Lamont, Oklahoma; **NSA** Barrow/Utqiagvik, Alaska; **ENA** Graciosa, Azores) or from a mobile facility (**AMF1**, **AMF2**, **AMF3**) or a mobile aerosol/atmospheric observatory deployment (**BNF**, **MAO**, **ENA-2**).
- The request needs campaign instrument profiles rather than model or radiosonde output: mobile mesonets, StickNets, optical disdrometers, radar wind profilers with RASS, Doppler lidar VAD winds, **AERI** thermodynamic retrievals, or research **UAS** ascent profiles.
- A NetCDF file contains `qc_<variable>` integer flags next to the measurement and you must decide which samples are usable rather than treating the flag as `0`/`1`.
- You must convert measured drop spectra into reflectivity, rain rate, or drop-size distribution parameters, or convert platform-relative winds into storm-relative winds.

## Required Inputs

- Platform identity and resolution: the ARM site or facility code plus the datastream name, or the EOL campaign name plus instrument; the UTC window; the native cadence and vertical resolution.
- The intended use, because it sets the flag policy: `climatological`, `process study`, `operational replay`, or `validation`, and whether suspect-but-in-range values may enter the statistic.
- For ARM order-based access: an ADC account, the datastream identifier, and the level (`b1` merged products are the usual analysis entry point). For EOL restricted holdings: a SPA data request and the DOI the catalog assigns.
- For campaign instruments: sensor height, heading reference (GPS course vs. compass), disdrometer bin edges and sampling area, lidar scan geometry, and UAS platform motion and lag characteristics.
- Check [ARM and EOL archives](references/arm-and-eol-archives.md) for access routes, datastream grammar, and quality-flag tables before querying, and [profiler, disdrometer, and AERI decoding](references/profiler-disdrometer-and-aeri-decoding.md) for the instrument math.

## Procedure

1. **Resolve the platform, level, and cadence before fetching.** Fix the site or facility code and the datastream; confirm that the level you want exists for the requested dates rather than assuming a `b1` product covers a deployment's whole campaign. Record whether the value is a measurement (profilers, disdrometers, AERI radiances) or a retrieval with assumed prior and error covariance (AERIoe, DLVAD, UAS winds).
2. **Fetch through the documented ARM route.** Use ADC at `adc.arm.gov` — the discovery front end redirects to `/discovery/`, and the Live API lives under `/armlive/`. For a bulk window, place a Data Discovery order and keep the order token or manifest ID with the analysis; the ADC publishes both a per-datastream order flow and registration-gated programmatic access. [ARM and EOL archives](references/arm-and-eol-archives.md#arm-data-center-adc) records which paths were checked and which remain documentation-only.
3. **Parse the ARM filename as a contract.** `<site><datastream><facility>.<level>.<YYYYMMDD>.<HHMMSS>.<ext>` — for example `sgpmetE13.b1.20240520.000000.nc`. The trailing timestamp is the file's start time in UTC, so a daily file at `000000` and an hourly file at `130000` are different objects with the same datastream. Never glob by extension alone: ARM NetCDF files appear with more than one extension, so read the order manifest.
4. **Decode `qc_<var>` before the value enters any computation.** The flag is a signed integer bitmask: bit 0 (`1`) marks a missing or not-reported value stored as `-9999`, bit 1 (`2`) a value below the variable's `valid_min`, bit 2 (`4`) a value above `valid_max`, and bit 3 (`8`) a change exceeding `valid_delta`. Higher bits are datastream-specific and include manual assessments. Read the variable's own `flag_masks` and `flag_meanings` attributes; they override any convention. Apply the filter policy the use case requires — `qc == 0` for climatology, bits `0`–`2` clear for operational replay that tolerates the delta bit, and never average flagged with unflagged samples.
5. **Fetch campaign holdings through the EOL catalog and SPA.** Search `data.eol.ucar.edu` by campaign, instrument, and date to resolve a dataset PID, then use the SPA request or order workflow for the files; most project portals publish an hourly or IOP-level archive listing. Keep the dataset PID and DOI with every derived product. [ARM and EOL archives](references/arm-and-eol-archives.md#ncar-eol-campaign-and-special-instruments) carries the campaign index.
6. **Convert platform-relative observations to earth-relative.** For a mobile mesonet, subtract the vehicle velocity from the measured air motion using heading from GPS course over ground (not a magnetic compass) and correct for the anemometer's mounting offset; then subtract the storm motion for storm-relative winds. For a disdrometer, quality-screen each drop by comparing its measured fall speed to the Gunn–Kinzer speed for its diameter class before summing moments. [Profiler, disdrometer, and AERI decoding](references/profiler-disdrometer-and-aeri-decoding.md) gives the formulas.
7. **Handle retrievals as retrievals.** Keep the AERI level scheme, the averaging kernel, and the degrees-of-freedom-for-signal diagnostics alongside the profile; treat DLVAD winds as valid only inside the lidar's range and SNR envelope; keep profiler and RASS values distinct because RASS measures virtual temperature. Reconcile instruments that sampled the same air mass by real time and height, not by file index.
8. **Record provenance and limits.** Preserve site or campaign, datastream or dataset PID, level, file start time, flag policy, and units. State whether a value was measured, retrieved, or derived, and note coverage gaps rather than interpolating through them.

## Output and Verification

Record for each product: platform and archive, datastream or dataset PID, level, UTC window, native cadence and vertical spacing, the exact field names read, units, the flag policy applied, and the count of samples excluded by each flag bit.

Checks that catch the usual failures:

- Confirm the file's internal `time` covers the requested window and that the file start time in the name matches the first sample.
- Verify that a `-9999` value is accompanied by bit 0 set; a `-9999` with a clear flag means the mask was not read.
- Report the fraction of samples removed by each bit separately, so a delta-flag product is not mistaken for a range-flag product.
- For a mobile mesonet, verify a stationary period returns wind speed near the measured value and check that a heading offset of `180°` flips the derived direction.
- For a disdrometer, verify the moment integral against the instrument's own rain-rate accumulator over the same interval within its published tolerance.
- For a profiler, check that the consensus time series has no gate-to-gate alternating velocities, which indicate a mis-indexed range gate rather than real structure.
- Label each finding at its evidence level — `Documented`, `Endpoint checked`, `Sample checked`, or `Decoded` — with the check time.

## Realistic Example

**Request:** Produce storm-relative surface winds and a 5-minute disdrometer rain rate for a VORTEX2 intercept, then compare the inflow layer with the ARM SGP profiler on the same afternoon.

1. **Datastream parse.** `sgp915rwpwindconC1.c1.20090527.120000.nc` — a name chosen to exercise the grammar, not a retrieved object — names the SGP 915 MHz radar wind profiler, dataset `915rwpwindconC1`, level `c1`, starting `2009-05-27 12:00 UTC`. The `c1` level tells you this is a processed product whose flags and consensus method belong to that datastream, not to the raw `a1` moments.
2. **Flag policy.** The analysis is operational replay, so bits `0`–`2` must be clear and bit 3 is tolerated but reported. If `40` of `720` samples carry bit 2, the profile keeps `680` samples and the report states `5.6 %` removed as out-of-range rather than "mostly good data".
3. **Mobile mesonet.** A probe reports wind `8.0 m s⁻¹` from `250°` while the vehicle runs east at `15 m s⁻¹` on a heading of `090°`. Decompose the relative wind into `U_rel = -8.0 sin 250° = +7.52` and `V_rel = -8.0 cos 250° = +2.74 m s⁻¹`, add the vehicle velocity `U_veh = +15.0`, `V_veh = 0.0`, giving earth-relative `U = +22.5`, `V = +2.7 m s⁻¹` — a wind of `22.7 m s⁻¹` from about `263°`. Skipping the vehicle term would have reported a gentle west-southwesterly on a day the storm was ingesting strong westerlies.
4. **Disdrometer.** With `N(D_i)` per class, compute `Z = Σ N(D_i) D_i^6 ΔD_i` and `R = 6π×10⁻⁴ Σ N(D_i) D_i^3 v_i ΔD_i` over the accepted classes only, then solve for `D0` as the diameter holding half the water content and convert to `N_w`. Report the range of accepted classes: a `Z` dominated by the smallest accepted bin usually means the Gunn–Kinzer screen rejected the real large-drop tail.
5. **Reconciliation.** Match the SGP `915` winds at the same height and minute to the mobile mesonet's surface vector; a `>5 m s⁻¹` disagreement at the lowest gate is more often a heading or time-alignment error than a meteorological signal.

## Material Limitations

- ARM order and programmatic access are registration-gated. An unauthenticated call to the Live API returns an HTTP error rather than data, and the exact method set must be confirmed from the ADC UI; treat every endpoint in this skill as documentation until a hosted check downloads a file.
- Datastream level definitions, `valid_min`/`valid_max`, `valid_delta`, and higher quality bits differ by datastream and are revised when a product is reprocessed. A flag policy that was correct for one product version is not transferable.
- AERI temperature and humidity are optimal-estimation retrievals with level-dependent information content; they are not measurements, and the bottom levels are strongly constrained by the prior. Report degrees of freedom for signal, not just profiles.
- DLVAD winds assume horizontal homogeneity across the scan, fail in precipitation and low aerosol, and are range-limited; profiler winds suffer from ground clutter in the lowest gates and from bird or insect contamination in the boundary layer.
- Disdrometer moments are sensitive to bin-edge assumptions, sampling-area corrections, and the fall-speed filter. Parsivel² undercounts small drops and mis-sizes non-spherical or splashing drops; `2DVD` resolves shape but needs its own calibration and matching window.
- Mobile mesonets carry thermometer aspiration lag, radiation error while moving slowly, and heading noise at low speed; StickNets use passive shields and show a daytime warm bias, so they are unsuitable for absolute temperature validation without a bias screen.
- Campaign archives are frequently restricted or embargoed, and file naming, calibration, and processing levels differ from ARM conventions. Do not merge a campaign product and an ARM datastream into one series without documenting the level and flag differences.
