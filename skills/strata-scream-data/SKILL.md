---
name: strata-scream-data
description: Retrieve and verify a bounded sample from NVIDIA STRATA's SCREAM Zarr archives or from a STRATA rollout. Use for storm-resolving research cases, cubed-sphere grids, precipitation fluxes, or comparisons with the source simulator.
metadata:
  source: self
  source_type: self
  risk: safe
---

# STRATA and SCREAM data

## When to Use

Use this skill to read a SCREAM simulation field, inspect a STRATA rollout, or design a reproducible emulation test. STRATA learns 10-minute updates from SCREAM and blends overlapping tiles on the global 4.9 km cubed-sphere grid. The public release includes code, a checkpoint, and three SCREAM simulation stores. [Research paper](https://arxiv.org/abs/2606.31248) · [Release](https://github.com/NVlabs/STRATA)

## Instructions

1. Resolve the question to a simulation, field, time or lead, vertical level, and region or column range. For STRATA output, record the checkpoint, initialization source, and any nudging or filtering. For a SCREAM reference, record the archive revision and simulation case. Use an operational weather service's cycle inventory for current forecast requests.
2. Read the array metadata before fetching. SCREAM's released Zarr stores use flat `ncol` and omit coordinate arrays. Use the release's index-to-time mapping and join the matching no-halo `ne1024pg2` coordinates by native column. Match a point by great-circle distance and report the cell center and offset. For STRATA output, valid time is initialization plus the lead in seconds, and the vertical index refers to a hybrid model level. [Bounded point lookup](references/philippines-geolocation.md)
3. Run the documented sample. Start with one time, variable, and native chunk. Confirm the requested byte range, the Zarr shard index, and the compressed payload before decoding. The released SCREAM arrays can return the fill value zero when a chunk is missing. Confirm that the payload exists before interpreting zero precipitation. [Data and replay](references/strata-sources.md)
4. Resolve precipitation units and sampling from the exact release. Keep liquid and ice separate unless the quantity requested is total water equivalent. To verify a STRATA emulation, compare the same field, time, level, and grid with the matched SCREAM simulation. Use cell-area weighting for error summaries on the cubed sphere. For an observation-based case, use a rollout initialized from a real analysis and time-matched observations.

## Example

Locate the SCREAM cell nearest the Mactan radar at `sdecadal` time index 1728. The matching grid center is 2.196 km from the site and its `T_2m` is 300.20099 K. Verify the same column's land fraction and raw precipitation using the [Philippine sample](references/philippines-geolocation.md#verified-results), and use [STRATA Zarr v3 and cube-face seam recipes](references/strata-zarr-recipes.md) for cross-face k-NN stencils and CRC32C shard-index parsing.

## Limitations

The October 2020 labels in `sdecadal` follow the imposed sea-surface temperatures. The atmosphere started from 1994 conditions. Use SCREAM as the reference for those cases. The paper reports 24-hour global rollouts and increasing errors in large-scale circulation with lead time. The hosted examples verify data access, decoding, and point geolocation. NVIDIA's reference global rollout uses multiple CUDA GPUs. [Dataset notes and GPU setup](https://github.com/NVlabs/STRATA#running-the-strata-v1-checkpoint) · [Evaluation](https://arxiv.org/html/2606.31248#S4.SS3)
