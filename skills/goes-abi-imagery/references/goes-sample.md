# GOES archive check

Use the GOES-19 full-disk Level 2 CMI Band 13 object from **2025-06-09**, in the nominal **18:00 UTC** slot. The archived object's SHA-256 is `6fbac1a6c89bc68c531971169eb9c3967537281781cb1a78ed400ca602d794dd`. Read the precise scan bounds from the file if comparing instruments. [Exact NOAA GOES-19 scene](https://noaa-goes19.s3.amazonaws.com/ABI-L2-CMIPF/2025/160/18/OR_ABI-L2-CMIPF-M6C13_G19_s20251601800211_e20251601809532_c20251601809581.nc)

| Zero-based row and column | Expected result |
| --- | --- |
| `1050, 1200` | Approximately **316.38 K**, quality code `0`, at **33.96626° N, 112.66702° W**. Compare to within **0.01 K** and **0.001°** in each coordinate. |
| `0, 0` | Off Earth. Expect a masked value and no Earth coordinates. |

Use the NOAA reference grid for an independent navigation check. Compare a calibrated value against a reader configured for the same field, or against the provider's documented packing and calibration. For multi-band GOES-19 `ABI-L2-MCMIPC` RGB recipes (Air Mass, Nighttime Microphysics, Day Cloud Phase, synthetic-green True Color, and `uint8 DQF` pitfalls) plus `ABI-L2-TPWC`/`DMWC`, see [satellite RGB and derived imagery](../../satellite-rgb-and-derived-imagery/SKILL.md); for `ABI-L2-ACHAC`/`ACTPC`/`ACMC` cloud retrievals, see [cloud cover, fog, and visibility](../../cloud-cover-fog-and-visibility/SKILL.md). For the L1b `Rad` retrieval and calibration plus the exact scan-angle to latitude-longitude math behind this pixel, see [ABI calibration and navigation](abi-calibration-and-navigation.md). [NOAA GOES-19 reference grid](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/documents/goes19_abi_full_disk_lat_lon.zip) · [CF conventions](https://cfconventions.org/conventions.html)
