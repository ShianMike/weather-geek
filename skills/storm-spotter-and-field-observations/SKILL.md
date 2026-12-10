---
name: storm-spotter-and-field-observations
description: Discover and verify trained storm spotter reports (SKYWARN), crowdsourced observations (mPING, Spotter Network, CoCoRaHS, ESSL EWOB), and mobile/field research archives (NCAR EOL, NOAA NSSL, FARM/CSWR DOW). Use to preserve observer provenance, authentication rules, and the boundary between eyewitness reports and calibrated measurements.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Storm spotter and field observations

## Overview

Spotter, volunteer, crowdsourced, and research-campaign datasets bridge gaps between fixed airport stations and operational radars, capturing ground-truth hail size, precipitation phase, visual tornado sightings, and mobile radar transects. However, they vary widely in sensor calibration, spatial sampling bias, access credentials, and privacy restrictions. [NWS SKYWARN](https://www.weather.gov/skywarn) · [NCAR EOL Data Archive](https://data.eol.ucar.edu/)

## When to Use

Use this skill when discovering or interpreting trained storm spotter reports, citizen-science precipitation/hail logs, live spotter-network metadata, or research field-campaign archives (such as VORTEX2, PERiLS, TORUS, PECAN, or Doppler on Wheels mobile radar deployments). For official forecast-office storm summaries, use [severe storm reports](../severe-storm-reports/SKILL.md); for decoding, QC, and displaying mobile research radar volumes (`RaXPol`, `DOW6–8`, `COW`, `PX-1000`, `OU-PRIME`), use [mobile research radars](../mobile-research-radars-raxpol-dow/SKILL.md).

## Prerequisites

Identify whether the request needs **crowd/volunteer reports** (visual or manual gauge entries) or **research field instrumentation** (mobile radars, mobile mesonets, dropsondes, or research soundings), confirm the target UTC window and geographic region, and verify API authorization or project data policies before retrieval.

## Instructions

1. **Select the observer or field-campaign route:**
   - **NWS SKYWARN & trained spotters:** Official spotter observations enter NWS operations and are redistributed publicly in [NWS LSR bulletins](https://api.weather.gov/products/types/LSR) and [IEM LSR GeoJSON](https://mesonet.agron.iastate.edu/geojson/lsr.php?hours=24) with explicit `SOURCE` strings (e.g., `Trained Spotter`, `Amateur Radio`, `Storm Chaser`).
   - **NOAA NSSL / OU mPING:** Crowdsourced precipitation type, hail, wind, and flooding reports submitted via mobile app. Check [mPING NSSL](https://mping.nssl.noaa.gov/) and [mPING API docs](https://mping.ou.edu/api/); public category/menu discovery endpoints exist, while `/mping/api/v2/reports` requires an authorized API token (HTTP 401 unauthenticated).
   - **CoCoRaHS & Spotter Network:** [CoCoRaHS](https://www.cocorahs.org/) collects daily volunteer rain, hail, and snow gauge measurements (frequently ingested into NWS LSRs with station IDs such as `NM-BR-459`); [Spotter Network](https://www.spotternetwork.org/) manages trained spotter/chaser positions and storm reports under registration and API terms.
   - **ESSL European Weather Observer (EWOB):** Crowdsourced European severe-weather and thunderstorm observations integrated alongside ESWD workflows. [ESSL EWOB](https://www.essl.org/cms/european-weather-observer/)
   - **Mobile & field-campaign research archives:** Search [NCAR EOL Field Data Archive](https://data.eol.ucar.edu/) and [NOAA NSSL projects](https://www.nssl.noaa.gov/projects/) for documented field campaigns (mobile radars, mobile soundings, aircraft dropsondes, and mobile mesonets). Consult [FARM/CSWR](https://www.cswr.org/) heritage documentation for Doppler on Wheels (DOW) deployments when `farmfacility.org` is unreachable from automated clients.
2. **Keep eyewitness, volunteer, and calibrated research measurements separate:**
   - Tag eyewitness estimates (estimated hail size, unmeasured wind gusts, visual funnel sightings) separately from calibrated sensors (CoCoRaHS 4-inch manual gauges, NCAR EOL quality-controlled soundings, or mobile radar sweeps).
   - Check timestamps and reporter movement carefully: mobile spotters and research vehicles move rapidly, so vehicle-mounted observations require per-timestamp GPS coordinates rather than static station locations.
3. **Respect privacy, terms, and operational safety boundaries:**
   - Do not scrape or redistribute private spotter coordinates, account handles, or unauthorized API streams; keep API tokens out of logs and notebooks.
   - This workflow supports post-event analysis, data discovery, and scientific verification only—never generate tactical storm-chasing routing, road-intercept directions, or claims about real-time physical safety in severe storms.
4. **Report provenance and gaps:** Document the source network, authentication requirement, observer/instrument class, exact timestamps, and any unverified or inaccessible endpoints.

## Example

Verify SKYWARN/volunteer attribution inside live NWS API LSR bulletins (`/products/types/LSR`), check mPING API v2 authorization requirements (`/mping/api/v2/category` vs `/mping/api/v2/reports`), and confirm NCAR EOL archive availability for field-campaign datasets. See [spotter and field source notes](references/field-sources.md) for verified payloads and access rules. Standalone pure-Python helpers for CoCoRaHS CSV trace/missing conventions, IEM LSR GeoJSON retrieval, NCAR EOL lookup rules, and report deduplication are in [field parser recipes](references/field-parser-recipes.md).

## Limitations

Crowdsourced and spotter networks concentrate along road corridors and populated areas, creating severe spatial bias and false-negative gaps in rural or nocturnal storms. mPING report retrieval requires an authorized API token (`HTTP 401` without credentials), Spotter Network feeds follow member/API terms, and `farmfacility.org` failed automated TLS/HTTP connections during checks on December 8, 2026 (requiring `cswr.org` or NCAR EOL cross-checks).
