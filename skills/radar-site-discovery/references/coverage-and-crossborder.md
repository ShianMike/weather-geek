# Radar site metadata, beam height, and cross-border mountainous coverage

## Required site inventory record

Always verify and record these attributes before ranking radars for an event or comparing two networks:
- **Operator & IDs**: National meteorological service, WMO/WIGOS ID (`0-<country>-0-<site>`), national site ID, ICAO/NOD alias, and display/composite node name.
- **Actual antenna position**: WGS84 latitude/longitude of the **radome/tower** (not city center), antenna feedhorn elevation (`height`, m above MSL/EGM96 or ellipsoid — keep the datum explicit), and radar band/beamwidth (~1° C/S-band).
- **Operational history**: Commission/decommission dates, dual-polarization upgrade dates, relocation offsets, and active scan schedule / lowest usable elevation tilt (`elangle`).

## Cross-border mountainous case: Beskydy / Lysá hora (`49.546°N, 18.448°E, 1323 m MSL`)

Mountainous cross-border basins require checking **both** horizontal distance **and** lowest-elevation `4/3`-Earth beam height plus terrain blockage rather than picking the closest radar by surface distance alone. Verified from live Dec 9, 2026 ODIM HDF5 volume headers:

| Network & Radar | Object verified (`2026-12-09`) | Antenna coords & elev | Slant distance $d$ | Lowest tilt `elangle` | Center beam height MSL (`4/3 Re`) | Height AGL above peak (`1323 m`) | Geometric & terrain caveat |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Czechia CHMI `czska` (Skalky)** | `T_PAYB50_C_OKPR_20261209143026.hdf` (`opendata.chmi.cz`) | `49.5011°N, 16.7885°E, 767.0 m MSL` | **`119.89 km`** | **`1.50°`** | **`4750.3 m`** | **`3427.3 m` AGL** | Closer horizontally (`119.9 km`), yet `1.50°` lowest scan clears shallow warm-sector orographic precipitation by `> 3.4 km` above Lysá hora (`~4.75 km` MSL). |
| **Slovakia SHMÚ `skjav` (Malý Javorník)** | `T_PAGZ41_C_LZIB_20261209143500.hdf` (`818,958 B`, SHA-256 `b826490ddd75068c`, `opendata.shmu.sk`) | `48.2556°N, 17.1524°E, 600.0 m MSL` | **`171.91 km`** | **`0.00°`** | **`2339.4 m`** | **`1016.4 m` AGL** | `52 km` farther south, yet `0.00°` lowest scan places the nominal beam centerline `~2.41 km` lower over Lysá hora; however, intermediate White Carpathian / Javorníky ridges along the azimuth cause partial low-beam occultation (`beam_MSL < ridge_MSL`). |

Use the standard `4/3`-Earth effective-radius geometry ($R_e = 6371\text{ km}$, $k_e = \frac{4}{3} R_e$) and cross-check both SHMÚ/CHMI neighboring volumes (including Polish IMGW **Brzuchania `12514`** / **Ramża**) and terrain elevation profiles along the ray before claiming clear low-level coverage or dry conditions in complex terrain.

See also [Radar site discovery and geometry Python recipes](site-discovery-recipes.md).
