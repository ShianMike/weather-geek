# Himawari deterministic regression cases

These cases exercise full-disk geometry, segment selection, and calibration against fixed public objects. Replay them with the [point workflow](workflow.md) from an isolated environment. Use Satpy 0.60.0 with nominal calibration for the reference. Times are the selected HSD segment's observation bounds, shown to millisecond precision. Compare coordinates within 0.00001° and values within 0.01 K or 0.01 percentage points.

## Fixed input and value checks

Coordinates are given as latitude, longitude. Image indices are zero-based. A full-disk row is distinct from its row within the selected segment.

| Scene and point | Expected segment and indices | Expected output |
| --- | --- | --- |
| H09, 2025-06-09 04:00 UTC, B13, Manila 14.5995°, 120.9842° | 04/10. Full row 1965, local row 315, column 1726. | **288.55476 K**, count 1874, center **14.60140867°, 120.99391256°**. Segment interval **04:02:38.300–04:04:04.568 UTC**. |
| H09, same B13 scene, Tokyo 35.6762°, 139.6503° | 02/10. Full row 966, local row 416, column 2704. | **253.94527 K**, count 2922, center **35.66437491°, 139.66145249°**. Segment interval **04:00:54.349–04:01:41.032 UTC**. |
| H09, same B13 scene, Sydney −33.8688°, 151.2093° | 09/10. Full row 4455, local row 55, column 3218. | **271.40406 K**, count 2446, center **−33.86494175°, 151.21755021°**. Segment interval **04:08:27.545–04:09:06.956 UTC**. |
| H09, same B13 scene, Samoa −13.8333°, −171.7667° | 07/10. Full row 3458, local row 158, column 4892. | **289.80933 K**, count 1828, center **−13.83835121°, −171.75807899°**. Segment interval **04:06:03.813–04:07:32.305 UTC**. This checks longitude wrap across the antimeridian. |
| H09, same nominal time, B01, Manila 14.5995°, 120.9842° | 04/10. Full row 3931, local row 631, column 3452. | **32.70588% reflectance**, count 576, center **14.59667821°, 120.98930259°**. Segment interval **04:02:37.862–04:04:04.135 UTC**. |
| H08, 2022-01-15 04:00 UTC, B13, Manila 14.5995°, 120.9842° | 04/10. Full row 1965, local row 315, column 1726. | **285.80024 K**, count 1973, center **14.60140867°, 120.99391256°**. Segment interval **04:02:38.394–04:04:04.665 UTC**. |

## Failure and coverage cases

| Case | Expected behavior |
| --- | --- |
| H09 B13 with London 51.5072°, −0.1276° | `outside-disk`. No calibrated value and no target segment download. Alternate GEO selector (Dec 9): route to **Meteosat 0° (`58.96°` VZA)** or Meteosat-IODC (`72.50°` VZA). For antimeridian Midway (`28.21°, -177.38°`), `GOES-18 West` (`54.95°` VZA) closely complements `Himawari-9` (`56.25°` VZA). |
| H09 B13 Manila, segment 04 removed from the listing | `segment-unavailable`. Keep the requested time and report which segment was required. |
| H09 B13 segment 04, local row 0 and column 0 | The native raw count is **65534** and the calibrated pixel is masked. Report outside scan. |
| Same point cell with the original count replaced by the header error count | The status is `error-pixel`. A decoded numeric return would fail this case. |
| A native segment with several concatenated bzip2 members | Expand the entire segment within the HSD size limit and check its declared byte length. |
| Truncated compressed object, invalid trailing bytes, incorrect length, or unexpected scene identity | Reject the input before reporting a decoded sample. |

The checks use native HSD headers and counts with Satpy's nominal calibration and `pad_data=False`. Compare its segment-local index with the HSD-based navigation in the workflow. Keep suspect quality or coverage visible even when the reader returns a number. [JMA HSD guide](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf) · [Satpy AHI reader](https://satpy.readthedocs.io/en/stable/api/satpy.readers.ahi_hsd.html)
