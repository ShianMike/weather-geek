---
name: space-weather-and-aurora
description: Retrieve and interpret space weather indices, solar X-ray fluxes, real-time L1 solar wind telemetry, and aurora forecasts from NOAA SWPC, GFZ Potsdam, Kyoto WDC Dst, and ESA Space Weather Network. Use when checking Kp/Ap storm levels, R/S/G scales, IMF Bz/Bt, GOES X-ray flare classes, or OVATION aurora probabilities.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Space Weather and Aurora

Retrieve geomagnetic indices, L1 solar wind magnetic/plasma telemetry, GOES solar X-ray fluxes, and aurora oval probabilities while preserving active spacecraft flags, energy bands, and provisional vs. definitive status.

## Overview

Space weather requests span distinct regimes: ground-magnetometer planetary geomagnetic indices (`Kp`, `ap`, `Ap`, `Dst`), geostationary solar X-ray fluxes (`0.1–0.8 nm` classification `A`/`B`/`C`/`M`/`X`), upstream L1 solar-wind monitors (IMF `Bt` / `Bz` GSM and proton speed/density), and empirical aurora oval forecasts (`OVATION`). Mixing unflagged inactive RTSW telemetry feeds, conflating `0.05–0.4 nm` with `0.1–0.8 nm` X-rays, or confusing provisional nowcasts with definitive monthly indices breaks scientific reproducibility.

## When to Use

- Check current or recent 3-hour `Kp`, `a_running`, and NOAA `R` (Radio Blackout), `S` (Solar Radiation), and `G` (Geomagnetic Storm) scales.
- Retrieve real-time L1 solar-wind magnetic field (`bt`, `bz_gsm` in `nT`) and plasma velocity (`km/s`) or density (`p/cm³`) while filtering `active: true` telemetry streams.
- Classify solar flares from GOES primary X-ray flux (`0.1–0.8 nm`, `W/m²`) or pull `OVATION` aurora visibility grids.
- Cross-check historical or definitive `Kp`/`Hp30`/`Hp60` indices from GFZ Potsdam or `Dst` from WDC Kyoto.

## Prerequisites

- Standard JSON/HTTP client (`urllib.request`, `json`); no API credentials required for NOAA SWPC or GFZ Potsdam Web Service.
- Reference [space weather sources](references/space-weather-sources.md), [space weather and aurora Python recipes](references/space-weather-recipes.md), and the [NOAA SWPC Portal](https://www.swpc.noaa.gov/).

## Instructions

1. **Resolve the physical regime, cadence, and provisional status.**
   - Determine whether the request concerns **geomagnetic activity** (`Kp`, `Dst`, NOAA `G` scale), **solar X-ray flares** (GOES XRS, `R` scale), **solar energetic particles** (`S` scale), **upstream L1 solar wind** (`bt`, `bz_gsm`, `proton_speed`), or **aurora visibility** (`OVATION`).
   - Distinguish operational real-time/nowcast feeds (`pre`, `nowcast`) from quality-controlled definitive archives (`def` at GFZ Potsdam and Final Dst at Kyoto WDC).
2. **Fetch geomagnetic indices and scales cleanly.**
   - **NOAA SWPC Kp & Scales:** Query `https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json` (JSON list of dicts on current SWPC endpoint) and `https://services.swpc.noaa.gov/products/noaa-scales.json` (`"0"` current conditions, `"-1"` past 24h peak).
   - **GFZ Potsdam:** Query `https://kp.gfz-potsdam.de/app/json/?start=<ISO_UTC>&end=<ISO_UTC>&index=Kp&status=<nowcast|def>` ([GFZ Kp](https://kp.gfz-potsdam.de/en/)) for definitive historical series (`Kp`, `ap`, `Ap`, `Hp30`, `Hp60`).
   - **WDC Kyoto Dst:** Consult [Kyoto WDC Dst](https://wdc.kugi.kyoto-u.ac.jp/dstdir/) for ring-current geomagnetic storm-time index (`nT`, quicklook vs. provisional vs. final).
3. **Decode L1 solar wind, GOES X-rays, and OVATION grids with contract checks.**
   - **L1 Solar Wind (RTSW):** Query `/json/rtsw/rtsw_mag_1m.json` and `/json/rtsw/rtsw_wind_1m.json` (note older `/products/solar-wind/mag-1-day.json` paths returned `404` on Dec 8, 2026). **Filter rows by `active: true`** (for example, `source: 'SOLAR1'`) and inspect quality flags (`overall_quality == 0`, `max_data_flag == 0`) rather than averaging across inactive backup sensors.
   - **GOES X-ray Flux:** Query `/json/goes/primary/xrays-1-day.json`, filter **`energy == '0.1-0.8nm'`** (standard long-wave flare band, NOT `0.05-0.4nm`), read `satellite`, `electron_contaminaton`, and classify `flux` (`<1e-7 A`, `<1e-6 B`, `<1e-5 C`, `<1e-4 M`, `>=1e-4 X`).
   - **OVATION Aurora:** Query `/json/ovation_aurora_latest.json`. Keep `Observation Time` distinct from `Forecast Time` (~30–60 min lead), and note each coordinate point is ordered `[longitude_deg_E, latitude_deg, probability]` (`0..359` longitude!).
4. **Route European space-weather requests.**
   - Direct ESA-affiliated regional space weather and ionospheric/solar products to [ESA Space Weather Network](https://swe.ssa.esa.int/) (portal registration may apply depending on product service).

## Example

**Request:** Assess global geomagnetic, solar-wind, X-ray, and aurora conditions around `2026-12-08 14:09 UTC` (verified).

1. **Geomagnetic & Scales:** SWPC `noaa-planetary-k-index.json` (`4,631 bytes`) reported latest 3-hour bin `2026-12-08T09:00:00`: **`Kp=1.67`**, `a_running=6`, `station_count=8`; `noaa-scales.json` (`1,099 bytes`) reported `R0/S0/G0` (`none`). GFZ Potsdam `nowcast` matched `2026-12-08T00:00:00Z` `Kp=1.0` (`status='pre'`).
2. **Solar Wind & X-rays:** Active L1 source `SOLAR1` (`rtsw_mag_1m.json` & `rtsw_wind_1m.json`, `overall_quality=0`) measured `Bt=3.9 nT`, `Bz_gsm=+0.79 nT`, `proton_speed=489.3 km/s`, `proton_density=1.59 p/cm³`. GOES-18 `0.1-0.8nm` X-ray flux at `14:08Z` was `5.315e-07 W/m²` (**class `B5.3`**).
3. **OVATION Aurora:** `Observation Time=2026-12-08T14:03:00Z`, `Forecast Time=2026-12-08T14:56:00Z`, `65,160` grid cells, peak probability **`20%`** at `[lon=117°E, lat=72°N]`.

See [space weather and aurora Python recipes](references/space-weather-recipes.md) for runnable SWPC `/json/rtsw/` vs retired `404` guards, `Dst` fixed-width parsing, `OVATION` grid lookup, and `R/S/G` classifiers.

## Limitations

- Real-time `Kp`, `RTSW`, and `Dst` quicklook values undergo monthly/annual baseline calibration and can shift slightly in GFZ `def` or Kyoto Final archives.
- Older documented `/products/solar-wind/*-1-day.json` endpoints returned HTTP `404` on December 8, 2026; use `/json/rtsw/rtsw_mag_1m.json` and `/json/rtsw/rtsw_wind_1m.json` instead.
- Ground-level Geomagnetically Induced Currents (GICs) and regional ionospheric TEC require specialized regional feeds (such as ESA SWE) beyond global planetary `Kp`.
