# Himawari archive and validation notes

## Find the source object

The public archive lists individual bzip2-compressed HSD segments. The full-disk collection uses `AHI-L1b-FLDK/YYYY/MM/DD/HHmm/`, with the UTC hour and minute in a single directory component. Treat a prefix as a search and confirm which files the bucket actually lists. [JMA cloud access information](https://www.data.jma.go.jp/mscweb/en/himawari89/cloud_service/cloud_service.html) · [Himawari cloud archive registry](https://registry.opendata.aws/noaa-himawari/)

For example, the Himawari-9 public bucket listed this object under the December 8, 2026 00:00 UTC slot:

```text
AHI-L1b-FLDK/2026/12/08/0000/HS_H09_20261208_0000_B01_FLDK_R10_S0110.DAT.bz2
```

The object name identifies platform H09, band B01, full-disk sector, resolution code R10, and segment 01 of 10. The timestamp identifies the nominal slot. Read the observation start and end from the HSD headers when quoting the interval. Consult any line observation-time metadata when the exact row time matters. [JMA HSD headers and segment fields](https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf)

The key and the header are two independent statements about the same object: block 1 carries the file name and timeline, block 2 the columns and lines, block 7 the segment number and its 1-based first image line. Comparing them catches a substituted or mislabelled object before any pixel is decoded. [HSD block structure](hsd-format.md#1-file-layout)

## Fresh-session check

For “Find Himawari-9 infrared brightness temperature near Manila for an exact UTC time,” search the full-disk band 13 product, confirm the resolved platform and scan, and identify the required segment with native navigation. Read the selected pixel using an existing HSD reader and retain kelvin as the value's unit. Compare a fixed pixel and its coordinates using an independent reference and check the handling of an outside-scan pixel. A metadata-only investigation can still return the exact data route and name the remaining check before a numeric value can be reported.
