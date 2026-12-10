---
name: mrrl-interrad-volumes
description: Find and verify MRRL InterRAD single-site radar volumes for Europe, Australia, and other participating networks. Use for .ar2v feeds, site aliases, scan times, and Level II-compatible data.
metadata:
  source: self
  source_type: self
  risk: safe
---

# MRRL InterRAD volumes

## Overview

The Mobile Radar Research Lab (MRRL) distributes selected weather radar scans through InterRAD. It converts supported observations to a NEXRAD Level II-compatible representation for clients such as GR2Analyst and Supercell Wx. The original radar operator remains the source of the observations. NOAA MRMS is a separate service for gridded multi-radar and multi-sensor products. [MRRL](https://mrrl.net/) · [Supercell Wx MRRL support](https://github.com/dpaulat/supercell-wx/releases/tag/v0.6.2-release) · [NOAA MRMS](https://www.nssl.noaa.gov/projects/mrms/)

## When to Use

Use this skill when you need reflectivity, radial velocity, or another available sweep moment from a specific InterRAD radar. For a regional rain total or reflectivity mosaic, select an operator's numerical composite for the area and interval.

## Prerequisites

Resolve a site or area, a UTC time window, and a requested moment. Use an Archive II reader that supports the feed's data, such as MetPy's `Level2File`. Read-only discovery uses the public polling index and the original operator's site records. [MRRL polling index](https://feeds.mrrl.net/polling/) · [MetPy Level II reader](https://unidata.github.io/MetPy/latest/api/generated/metpy.io.Level2File.html)

## Instructions

1. Match the InterRAD directory alias to the original network and physical site. Check the operator's site record against the decoded file's station label and antenna coordinates. Keep the feed alias and the original ID in their own namespaces.
2. List the site's directory and choose a file near the requested time. Open one matching `.ar2v` object and verify its Archive II signature, station ID, sweep inventory, and actual volume and ray times. Use the filename as a lookup time and the decoded time for matching observations.
3. Inspect the requested sweep and moment. Use the moment's own gate origin and spacing. Record the observed elevation and azimuth, units, quality codes, and the extent of valid coverage. Some readers map several quality states to missing values. Check the packed codes if the distinction matters.
4. Report the original operator, feed and alias, object URL, nominal and observed times, moment and geometry, and any missing sweeps or quality fields. If the feed is stale, inaccessible, or lacks the moment, check the national operator's native files for the same site and time.

## Example

For “Check the lowest-elevation reflectivity sweep from Essen,” match `ESS_` to DWD's Essen radar and use the volume's own sweep angle and ray times. The [InterRAD verification notes](references/interrad-feed.md) contain observed checks for Essen and Halls Creek, Australia, and [InterRAD Python recipes](references/interrad-recipes.md) cover polling parsers, `MetPy` decoding, and azimuth-shift audits.

## Limitations

Site and moment availability vary with the upstream feed. Verify the requested date and the operator's reuse terms. The polling index and historical archive have separate availability.
