---
name: weather-station-discovery
description: Find weather stations, gauges, airport stations, marine platforms, or radiosonde sites. Use for WIGOS IDs, network crosswalks, station history and variable availability.
metadata:
  source: self
  source_type: self
  risk: safe
---

# Weather station discovery

## When to Use

Use this skill when the best station, network or identifier for an observation still needs to be resolved.

## Prerequisites

- Target point coordinates (`lat, lon`), elevation (`m`), UTC time interval, and required variable family (`T`, `PRCP`, upper-air sounding, etc.).
- Python standard library (`math`, `csv`, `re`, `datetime`) and an HTTP client (`requests`) when pulling live station catalogs; see [Station discovery recipes](references/station-discovery-recipes.md).

## Instructions


1. Resolve the location, time range, variables, and reporting interval needed. Pick a station type suited to the measurement. For example, use a gauge for accumulated rainfall and an upper-air site for a sounding.
2. Search the operator's inventory and data-service catalog. Use WMO station metadata to cross-check internationally reported sites. Check the measured elements and availability for the requested period. A record in a registry establishes site identity.
3. Preserve the operator, network and native ID, WIGOS or other IDs with their namespaces, coordinates, reported elevation and its reference, and effective dates. Retain leading zeros and crosswalk IDs with evidence before joining records.
4. Rank candidates by variable availability, history, exposure, elevation, and cadence as well as distance. Check station relocation, changes in operation, and whether a matching observation feed actually exists.

## Report

Return the preferred station and useful alternatives. Give identifiers and metadata sources, location, relevant variables, published feed and date range where known, and unresolved coverage. Separate station or instrument elevation from barometer or sensor height if the provider labels them separately.

## Example

Find a Manila station with surface temperature observations in a requested interval. Cross-check the station identifiers and verify an actual report. [Station directory examples](references/station-directories.md) · [Relocations, crosswalks, trace/zero/missing & regional decodes](references/station-identity-fixtures.md) · [Station discovery recipes](references/station-discovery-recipes.md)

## Limitations

A published station record establishes metadata. Measurement availability varies by instrument, collection, site history, and date.
