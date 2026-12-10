---
name: weather-observation-fetching
description: Retrieve and verify timed weather observations from a known station or feed. Use for SYNOP, BUFR, rain gauges, hourly or daily station data, and soundings.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather observation fetching

## When to Use

Use this skill when the provider or network is known and the request needs published in-situ observations for a specific time window.

## Prerequisites

- Known network/operator, station or platform identifier, requested variable(s), and exact UTC time bounds.
- Python `stdlib` (`csv`, `hashlib`, `json`, `calendar`, `datetime`) plus `requests` (or `paho-mqtt` + `eccodes` for WIS2 BUFR4 streams); see [Observation fetching recipes](references/observation-fetching-recipes.md).

## Instructions


1. Resolve the network and station or platform ID, requested variables, and time bounds. Check the dataset's local reporting day or observation schedule, then express the selected interval in UTC. Keep the source's time convention available for reproduction.
2. Choose the producer's documented API, feed, or archive. Verify actual access, time range, and variable availability. For WIS2, use the dataset record to locate the distribution topic or service. Identify whether the response is an observation, summary, or climatological normal.
3. Retrieve only the time and variables needed. Preserve the exact source object or request, report or row IDs, observation times, original quantity and units, and QC flags. Use an established reader for BUFR and retain the decoded descriptor, associated fields, and quality flags where provided. [ECMWF ecCodes documentation](https://sites.ecmwf.int/docs/eccodes/)
4. Apply the dataset's rules for duplicate or corrected reports. Check whether rain fields express depth over an interval or a rate, and preserve trace precipitation, valid zero, and missing values. For soundings, keep launch time, the reported vertical coordinate and its reference, and any data gaps.

## Verify and report

Compare a row or level with the original report or producer table. Check the station ID, time, unit, quality code, and the boundaries of any accumulation window. Return the observations with actual coverage and any stations or times with gaps. Document any resampling or conversion that affected the result.

## Example

Retrieve a station's daily rain record and confirm the local reporting interval, source units and trace-rain flag. [Observation archive notes](references/observation-archives.md) · [WIS2 end-to-end MQTT & BUFR](references/wis2-end-to-end.md) · [Philippine DOST-ASTI & PAGASA gauges](references/philippines-gauges.md) · [Observation fetching recipes](references/observation-fetching-recipes.md)

## Limitations

Stations can omit reports or issue corrections. Check the feed's duplicate and correction rules and disclose any missing intervals.
