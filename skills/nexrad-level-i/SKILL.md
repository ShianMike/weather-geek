---
name: nexrad-level-i
description: Locate and verify archived NOAA NEXRAD Level I raw I/Q receiver time series (NCEI C01597 / DSI-6501) and reconstruct pulse-pair moments from complex baseband, including Doppler velocity with its Nyquist, spectrum width, ZDR, rho_HV, Phi_DP, and GMAP clutter filtering. Use for research events, receiver formats, and signal-processing comparisons.
metadata:
  source: self
  source_type: self
  risk: safe
---

# NEXRAD Level I

## When to Use

Use this skill for archived receiver samples or reproducing part of a radar signal-processing workflow.

## Instructions


1. Confirm the need for raw Receiver/Signal Processor time series, such as reproducing a signal-processing step. Resolve the research event, station, UTC interval, elevation, and required signal channels when known.
2. Search NOAA NCEI's Level I Event Data catalog. Its holdings are case studies from operational or test radar sites. Read the event summary and verify which station, elevations and capture times actually exist. Level I availability is event-based. The collection is archived as `DSI-6501` (dataset ID `C01597`) with captures from `RVP8`/`RVP9` signal processors; routine operations publish only Level II moments, so Level I requires a designated field campaign, research, or engineering capture and is order-fulfilled rather than browsable as a continuous archive. [NOAA Level I event catalog](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01597)
3. Use the Archive I Receiver/Signal Processor interface control document linked from the catalog. Match the recorded format and software revision to a compatible reader. Check record lengths, byte order, sample representation, channel labeling, time fields, and signal metadata before decoding.
4. When reconstructing a radar moment, document the processing and instrument metadata used, such as pulse and sampling configuration, calibration, and quality controls. Use coincident validated moments for comparison if available, with the same site, time, elevation, and range. The pulse-pair math — `T_s = 1/PRF`, lag-0 power `R(0)` for noise-subtracted SNR and reflectivity, lag-1 autocorrelation `R(1)` for velocity `v = -(lambda / (4 * pi * T_s)) * arg(R(1))` with Nyquist `v_a = lambda * PRF / 4`, spectrum width, dual-pol `Z_DR`, `rho_HV`, and `Phi_DP`, plus GMAP/notch ground-clutter suppression and a deterministic synthetic I/Q verification snippet — is written out in [Level I I/Q processing](references/level-i-iq-processing.md).

## Verify and report

Record the event summary, exact files and capture times, checked format or reader, and any incomplete data. Check continuity and a known metadata field against the event summary. Report when only an event listing was verified and which checks a decoded result still needs.

## Example

Find an Archive I research event with the needed station and elevation. Check the event summary against the listed capture times and channels. [Archive I access notes](references/archive-i.md) The pulse-pair reconstruction math and the synthetic I/Q verification for those captures are in [Level I I/Q processing](references/level-i-iq-processing.md).

## Limitations

Archive I is an event collection. Available channels, sites, elevations and capture times vary by event.
