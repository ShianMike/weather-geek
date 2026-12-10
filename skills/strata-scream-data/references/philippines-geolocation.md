# Geolocate a SCREAM sample in the Philippines

This check joins two public inputs. The NERSC `ne1024pg2` SCRIP grid supplies cell centers in native SCREAM column order. The Hugging Face `sdecadal` Zarr store supplies simulation fields in the same order. The check uses a single frame at index `1728`, labeled `2020-10-13T00:00:00Z` by the release. The label reflects prescribed sea-surface temperatures. The atmospheric simulation started in 1994. [NERSC grid directory](https://portal.nersc.gov/cfs/e3sm/terai/sim_data/) · [SCREAM archive notes](https://github.com/NVlabs/STRATA#running-the-strata-v1-checkpoint)

## Resolve a native column

1. Use the no-halo `ne1024pg2` grid and preserve its `grid_size` index as `ncol`. One face contains 4,194,304 columns. Within a face, the order is coarse element row `j`, element column `i`, subcell row `q`, then subcell column `p`, with `q` and `p` each in `0..1`. The zero-based column is `face * 4194304 + 4 * (j * 1024 + i) + 2 * q + p`. The corresponding face raster row and column are `2*j+q` and `2*i+p`. [Pinned mesh generator](https://github.com/NVlabs/STRATA/blob/d56a78caf410bd58dd9082765d2826ed98479374/data_prep/scrip_generation/generate_exodus_meshes.py) · [Pinned face conversion](https://github.com/NVlabs/STRATA/blob/d56a78caf410bd58dd9082765d2826ed98479374/screamcast/cubesphere_transforms.py)
2. Match a point to a grid center using great-circle distance. Use the full grid if it is already staged. For a bounded read in this region, the +Y cube face has zero-based index 1. In radians, let `u = cot(lon)` and `v = tan(lat) / sin(lon)`. The candidate coarse element is `i = floor((π/4 - atan(u)) * 2048/π)` and `j = floor((π/4 + atan(v)) * 2048/π)`. Read the four child centers of each element in its surrounding 3×3 block and pick the closest of the 36 centers. This particular shortcut assumes the point and candidate block are in the interior of face 1. For a point near a face edge, check the adjacent face too. Keep the chosen center, offset distance, column, and lookup method with the sample.
3. Verify the column mapping before using data. The check independently computed the 108 candidate cell centers using NVIDIA's mesh algorithm and matched the published SCRIP values to within `3e-14` degrees. The archive's `landfrac` gave a second check using inland, coastal, and offshore samples.

## Replay

The grid file is NetCDF classic with 64-bit offsets (`CDF-2`). The verification used HTTP ranges and transferred about 0.41 MB of grid data, including the 16,384-byte prefix and six coordinate spans. The 2,415,919,984-byte object returned HTTP 206 with the requested bounds. Read and verify the header before using the recorded offsets. Its first 876 bytes had SHA-256 `7de6f327715cbb686e5f392462d5d06688d08b614bb284ccabd00113633faf5e`. [Exact SCRIP grid](https://portal.nersc.gov/cfs/e3sm/terai/sim_data/ne1024pg2_scrip_c20191125.nc) · [NetCDF classic specification](https://docs.unidata.ucar.edu/netcdf-c/current/file_format_specifications.html)

- `grid_center_lat` starts at byte `201327468` and `grid_center_lon` at byte `402654060`. Both store 25,165,824 big-endian float64 values in degrees. To replay a known cell at column `n`, fetch the eight bytes starting at `variable_start + 8*n` for each coordinate. For the 36-way lookup, fetch the span from the first candidate through the last and select only the candidate columns. Check the `Content-Range` and object identity on each read.
- Use [the pinned Zarr metadata](strata-sources.md#sample-verification) and the same CRC32C and Zstandard procedure. Read the offset and length pair at byte `16` of the decoded shard index for face 1, then verify the payload hash. Select `ncol - 4194304` from the decoded little-endian `<f4` array. The four weather chunks below transferred 30,842,128 compressed bytes.
- For `landfrac`, divide the global `ncol` by the chunk length `196608`. The quotient is the `landfrac/c/<chunk>` key and the remainder indexes the decoded little-endian float32 data. The three checked keys were `landfrac/c/34`, `landfrac/c/36`, and `landfrac/c/35`, in the table's order.

| Shard key | Shard bytes | Face 1 payload byte range, inclusive | Compressed payload SHA-256 |
| --- | ---: | --- | --- |
| `T_2m/c/1728/0` | 74,481,858 | `12420379–24602621` | `680d04193bdac13ce2b75b4964df3e5d59b4e85035baa5e9392d95e403d611fd` |
| `ps/c/1728/0` | 73,566,367 | `12347418–24548086` | `5d057a447608e5199c069751cd4b4f8c2a7730216a7eec02dfa69ea578df48c8` |
| `precip_liq_surf_mass_flux/c/1728/0` | 42,311,456 | `6299209–12408375` | `720961c1991b449112b8d7752c67fd9e6db2ee3b7799c7538e362cf0086d7576` |
| `precip_ice_surf_mass_flux/c/1728/0` | 14,940,878 | `30294–380342` | `07a873e900c78282b7bd215930e291d5f485ca483971d22d013e933d1606641c` |

## Verified results

All three points used the same `sdecadal` revision `15009ae8e71dee9b425fcdb05c938235201bd07b`. Site coordinates identify the target for the grid lookup. The values are SCREAM simulations at the selected cell centers. `ps` is surface pressure. The offshore control was placed east of Mactan at 127°E. [Mactan radar inventory](https://www.typhooncommittee.org/docs/TCP-23EDITION2026.pdf#page=57) · [PAGASA Science Garden station](https://wis.pagasa.dost.gov.ph/oapi/collections/stations/items/0-20000-0-98430?f=json) · [Model variable definitions](https://arxiv.org/html/2606.31248#A4)

| Target (latitude, longitude) | Native column | Grid center (latitude, longitude) | Distance | Land fraction | `T_2m` (K) | `ps` (Pa) |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Mactan radar (10.32272222, 123.98028056) | 6,868,491 | 10.30648308, 123.99169976 | 2.196 km | 0.885495 | 300.20098877 | 101128.9921875 |
| Science Garden (14.64666667, 121.04444444) | 7,085,444 | 14.66459010, 121.04736426 | 2.018 km | 1.0 | 299.34027100 | 100804.6953125 |
| Philippine Sea (10.32272222, 127.0) | 6,893,201 | 10.33075241, 126.97998108 | 2.365 km | 0.0 | 301.21096802 | 101059.65625 |

The liquid precipitation raw values were `7.306584130046742e-14`, `2.4034334567576802e-14`, and exact zero at the respective cells. The ice array contained exact zero at each cell. The check verified the shard-index checksum, fetched the declared payloads, and recorded their SHA-256 hashes for replay. Retain tiny positive values at source precision and confirm the sampling interval and units before deriving any accumulation. [Precipitation unit notes](strata-sources.md#interpret-the-arrays)

See also: [STRATA Zarr v3 and cube-face seam Python recipes](strata-zarr-recipes.md).
