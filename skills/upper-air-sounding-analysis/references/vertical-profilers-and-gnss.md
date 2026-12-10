# Vertical profile and specialized atmospheric observations (ceilometers, Doppler lidar, wind profilers, AMDAR, GNSS PWV)

All routes below were verified on December 9, 2026.

| Measurement Type | Operator / Network & Endpoint | Format, Access & Terms | Verified Dec 9, 2026 Checks & Notes |
| --- | --- | --- | --- |
| **Ceilometer cloud base & classification** | **ACTRIS Cloudnet** REST API (`https://cloudnet.fmi.fi/api/files?product=classification&limit=3`) | Keyless CF NetCDF (`measurementDate`, site ID, `downloadUrl`), CC BY 4.0 / Cloudnet attribution | **Decoded** `20261209_mindelo_classification.nc` (`265,271 B`, SHA-256 `02c0ce7171a4442b...`, Mindelo Cabo Verde): `cloud_base_height_amsl` `1,624/1,627` valid (`730.1–13,544.8 m`, first `10,177.42 m`), `target_classification`, `height`, `rain_detected`. |
| **Doppler lidar & CHM15k lidar** | **ACTRIS Cloudnet** (`?product=doppler-lidar` & `?product=lidar`) + [EUMETNET E-PROFILE](https://www.eumetnet.eu/observations/vertical-profile-observations/) | Keyless CF NetCDF (`Cabauw wls200s`, `Evora chm15k`); E-PROFILE portal `HTTP 200` | **Decoded** `20261209_cabauw_wls200s_dca88604.nc` (`24,068,361 B`, SHA-256 `cb11b3b97831c4a2...`, Cabauw NL): radial velocity `v` (`m s-1`), shape `(35328, 194)`, `226,696` valid cells (`sample = -0.410 m/s`), `zenith_angle`, `range`, `beta`. |
| **Boundary-layer wind profilers** | **NOAA PSL Data Display** ([psl.noaa.gov/data/obs/datadisplay/](https://psl.noaa.gov/data/obs/datadisplay/)) & E-PROFILE | Web display & real-time profiler plots (`HTTP 200` on `data-products.html` & `datadisplay`); legacy `downloads.psl.noaa.gov/psd2/data/realtime/Radar915/Winds/` returned `HTTP 404` | **Endpoint checked** (`HTTP 200` Dec 9 on `/data/obs/datadisplay/`); check station elevation, beam mode (`low`/`high`), SNR consensus flag, and UTC averaging window before comparing `z (m AGL)` against radiosondes or NWP hub-height winds. |
| **Aircraft AMDAR / ACARS** | **NOAA MADIS ACARS/AMDAR** ([madis.ncep.noaa.gov/madis_acars.shtml](https://madis.ncep.noaa.gov/madis_acars.shtml)) & WMO ABO | Portal documentation (`HTTP 200` Dec 9); restricted operational airline ACARS feeds require MADIS research/operational credentials per WMO ABO/AMDAR access rules | **Documented / Endpoint checked** Dec 9 (`44,266` chars). Retain airline de-identification rules, pressure altitude (`FL`), ascent/descent vs cruise phase, and latency/QC flags. |
| **GNSS Zenith Total Delay & PWV** | **Nevada Geodetic Laboratory (NGL)** ([geodesy.unr.edu/gps_timeseries/IGS20/trop/](https://geodesy.unr.edu/gps_timeseries/IGS20/trop/)) & **E-GVAP** | Keyless zipped SINEX/TROPO ASCII (`<SITE>.<YYYY>.trop.zip`) organized by 4-char GNSS station ID (`0ABI/`, `ALGO/`, `GOLD/`, etc.); legacy `/gps_timeseries/trop/` returned `HTTP 404` | **Sample checked** (`ALGO.2026.trop.zip`, `2,061,416 B`, SHA-256 `4b1b46a224b2396e...`, Dec 9) extracting daily gzipped SINEX `ALGO.2026.001.trop.gz`. Note station metadata rows (` ALGO  A 0001 P ...`) precede the numerical `+TROP/SOLUTION` block (`ALGO YY:DDD:SSSSS TROTOT STDEV ...`); pair `TROTOT` (`mm`) with surface pressure $P_s$ (Saastamoinen ZHD) and $T_m$ for IWV/PWV (`kg m⁻²` / `mm`). |

## UNR NGL GNSS SINEX TROPO to PWV decode

Each `IGS20/trop` yearly ZIP holds one gzipped SINEX TROPO file per day (`<SITE>.<YYYY>.<DDD>.trop.gz`, 5-minute epochs, so 288 solution rows per day per the NGL README). A file starts with `%=TRO` and carries the mandatory `TROP/DESCRIPTION`, `TROP/STA_COORDINATES`, and `TROP/SOLUTION` blocks; station metadata rows (` ALGO  A 0001 P ...`) precede the numerical block, whose rows read `<SITE> YY:DDD:SSSSS TROTOT STDEV ...` with `TROTOT` (zenith total delay, `ZTD`) and `STDEV` in millimetres. Two format rules from the NGL notes: missing values are flagged `999.9`, and the two gradient columns `TGNTOT`/`TGETOT` (with their `_SIG` columns) are **interchanged** in the files due to a formatting error — do not use the gradient columns without accounting for the swap. A one-line probe: `zgrep -A1000 -m1 '^[+-]TROP/SOLUTION' SITE.YEAR.DDD.trop.gz | tail -n+3`. [NGL tropospheric products README](https://geodesy.unr.edu/gps_timeseries/README_trop2.txt) · [IGS SINEX TRO format](https://files.igs.org/pub/data/format/sinex_tropo.txt)

### Askne & Nordius (1987) conversion

Convert `TROTOT` to precipitable water with the wet-refractivity relation of Askne & Nordius (1987) and the Bevis et al. (1992) constants:

1. `ZTD = TROTOT` (`mm`).
2. Zenith hydrostatic delay, Saastamoinen (Davis et al. 1985 form): `ZHD = 2.2768 * P_s / (1 - 2.66e-3 * cos(2*lat) - 2.8e-7 * H)` (`mm`), with `P_s` in `hPa` at the antenna, latitude `lat` in degrees, and orthometric height `H` in metres.
3. `ZWD = ZTD - ZHD` (`mm`).
4. Mean temperature `T_m = 70.2 + 0.72 * T_s` (`K`), with `T_s` the surface temperature in `K`.
5. `PWV = Pi(T_m) * ZWD` (`mm`, numerically `kg m-2`), with `Pi(T_m) = 1e5 / (R_v * (k2' + k3 / T_m))`, `R_v = 461.5 J kg-1 K-1`, `k2' = 22.1`, `k3 = 3.739e5`. Check: `Pi(275 K) = 0.157`, inside the canonical `0.15-0.16` range.

Pair the SINEX file with surface pressure and temperature from a nearby station or reanalysis, corrected to the antenna height, and read the station latitude and height from the `TROP/STA_COORDINATES` block or the NGL station page. Flag non-physical results (negative `ZWD`, missing `P_s`/`T_s`, `999.9` sentinels) instead of reporting them.

```python
import math, re, gzip, zipfile
from datetime import datetime, timedelta

def parse_sinex_tropo(sinex_text):
    """Parse a SINEX TROPO +TROP/SOLUTION block -> [(epoch_utc, ztd_mm, stdev_mm), ...]."""
    rows, in_block = [], False
    for line in sinex_text.splitlines():
        if line.startswith("+TROP/SOLUTION"):
            in_block = True
            continue
        if line.startswith("-TROP/SOLUTION"):
            break
        if not in_block or line.startswith("*") or not line.strip():
            continue
        tok = line.split()
        if len(tok) < 4:
            continue
        site, epoch, trotot, stdev = tok[:4]
        m = re.match(r"(\d{2}):(\d{3}):(\d{5})$", epoch)
        if not m:
            continue
        yy, doy, sec = (int(g) for g in m.groups())
        epoch_utc = datetime(2000 + yy, 1, 1) + timedelta(days=doy - 1, seconds=sec)
        try:
            ztd_mm, std_mm = float(trotot), float(stdev)
        except ValueError:
            continue
        if abs(ztd_mm - 999.9) < 0.05:  # missing flag; a real ZTD is ~2000+ mm
            continue
        rows.append((epoch_utc, ztd_mm, std_mm))
    return rows

def saastamoinen_zhd_mm(ps_hpa, lat_deg, h_m):
    """Zenith hydrostatic delay in mm (Davis et al. 1985 form of Saastamoinen)."""
    return 2.2768 * ps_hpa / (1.0 - 2.66e-3 * math.cos(2.0 * math.radians(lat_deg)) - 2.8e-7 * h_m)

def pi_factor(tm_k, k2p=22.1, k3=3.739e5, rv=461.5):
    """Askne & Nordius (1987) / Bevis et al. (1992): PWV = Pi(Tm) * ZWD, both in mm."""
    return 1e5 / (rv * (k2p + k3 / tm_k))

def pwv_from_trotot(trotot_mm, ps_hpa, ts_k, lat_deg, h_m):
    """Full chain ZTD -> ZHD -> ZWD -> PWV (mm); returns None when non-physical."""
    zhd_mm = saastamoinen_zhd_mm(ps_hpa, lat_deg, h_m)
    zwd_mm = trotot_mm - zhd_mm
    if zwd_mm < 0:
        return None
    tm_k = 70.2 + 0.72 * ts_k
    return pi_factor(tm_k) * zwd_mm

# Replay against the checked sample (ALGO.2026.trop.zip, 2,061,416 B, SHA-256 4b1b46a224b2396e...):
# with zipfile.ZipFile("ALGO.2026.trop.zip") as zf:
#     text = gzip.decompress(zf.read("ALGO.2026.001.trop.gz")).decode("ascii")
# rows = parse_sinex_tropo(text)  # expect 288 five-minute epochs for 2026-01-01
```

**`Decoded` (`2026-12-10T04:15Z`, `xarray 2025.12.0`, `zarr 3.4.2`, `requests 2.34.2`):** Downloaded `https://geodesy.unr.edu/gps_timeseries/IGS20/trop/ALGO/ALGO.2026.trop.zip` (`2,061,416 B`, SHA-256 `4b1b46a224b2396e...`, `316` daily `.gz` members `001..318`, `STA_COORDS`: `ALGO IGS20_ NGL`, `lat = 45.9558°N`, `lon = -78.0714°E`, `h = 200.9 m`), decompressed two seasonal daily files, and converted `TROTOT` using co-located `ARCO-ERA5` (`full_37-1h-0p25deg-chunk-1.zarr-v3` nearest `0.25°` node `46.00°N, 282.00°E`) `surface_pressure` and `2m_temperature`:

- **Winter (`ALGO.2026.001.trop.gz`, `2026-01-01T00:00Z`, epoch `26:001:00000`, `288` valid rows):** `TROTOT = 2228.1 ± 3.9 mm`, `sp = 961.29 hPa`, `t2m = 259.66 K` -> `ZHD = 2188.60 mm`, `ZWD = 39.50 mm`, `Pi = 0.14680` -> **`GNSS PWV = 5.80 mm`** (ERA5 `tcwv = 2.84 mm`).
- **Summer (`ALGO.2026.196.trop.gz`, `2026-07-15T18:00Z`, epoch `26:196:64800`):** `TROTOT = 2374.1 ± 2.2 mm`, `sp = 977.26 hPa`, `t2m = 297.23 K` -> `ZHD = 2224.95 mm`, `ZWD = 149.15 mm`, `Pi = 0.16198` -> **`GNSS PWV = 24.16 mm`** (ERA5 `tcwv = 22.28 mm`).
- **Critical pitfall verified during replay:** Naive sea-level fallback (`ps = 1000.0 hPa`) on `2026-01-01` overestimated `ZHD = 2276.73 mm > TROTOT = 2228.1 mm`, producing non-physical negative `ZWD = -48.63 mm` (`pwv_from_trotot -> None`). Always pair SINEX `TROTOT` with barometrically height-adjusted station/reanalysis surface pressure (note even raw `0.25°` `sp` differs slightly from true antenna height `200.9 m`).

Always pair vertical profile datasets with explicit height datum (`AMSL` vs `AGL`), timestamp convention (instantaneous launch vs rolling dwell window), and instrument QC flags.
