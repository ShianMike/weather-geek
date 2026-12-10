# Decoding, QC, and Display Recipes (RaXPol, DOW, PX-1000, DORADE)

Verified Python workflows tested (`Python 3.13.16`, `xradar 0.14.0`, `netCDF4 1.7.5.1.post1`, `arm-pyart 2.3.0`, `matplotlib 3.10.0`) on December 9, 2026 UTC.

## 1. HTTP Range Extraction from Large OU ARRC ZIP Archives

Because OU ARRC hosts 200 MB–2.1 GB `.zip` archives on an Apache server supporting **`Accept-Ranges: bytes`**, retrieve a single sweep without downloading the entire archive:

```python
import struct, urllib.request, zlib
from pathlib import Path

def list_and_extract_zip_entry(url: str, target_suffix: str, out_dir="/tmp") -> Path:
    req_h = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "WeatherGeek/1.0"})
    with urllib.request.urlopen(req_h, timeout=25) as r:
        clen = int(r.headers["Content-Length"])

    # Fetch last 128 KiB to read EOCD + Central Directory (extend tail if Archive TOC > 128 KiB)
    tail = min(clen, 131072)
    req_cd = urllib.request.Request(url, headers={"Range": f"bytes={clen - tail}-{clen - 1}"})
    with urllib.request.urlopen(req_cd, timeout=25) as r:
        buf = r.read()

    eocd_idx = buf.rfind(b"PK\x05\x06")
    _, _, _, _, _, cd_size, cd_offset, _ = struct.unpack("<IHHHHIIH", buf[eocd_idx : eocd_idx + 22])
    cd_start_in_tail = cd_offset - (clen - tail)
    if cd_start_in_tail >= 0:
        cd_buf = buf[cd_start_in_tail : cd_start_in_tail + cd_size]
    else:
        req_cd2 = urllib.request.Request(url, headers={"Range": f"bytes={cd_offset}-{cd_offset + cd_size - 1}"})
        with urllib.request.urlopen(req_cd2, timeout=25) as r:
            cd_buf = r.read()

    pos = 0
    while pos + 46 <= len(cd_buf) and cd_buf[pos : pos + 4] == b"PK\x01\x02":
        vals = struct.unpack("<IHHHHHHIIIHHHHHII", cd_buf[pos : pos + 46])
        csz, fn_len, ex_len, cm_len, lfh_off = vals[8], vals[10], vals[11], vals[12], vals[16]
        fname = cd_buf[pos + 46 : pos + 46 + fn_len].decode("utf-8", errors="replace")
        if fname.endswith(target_suffix):
            end = lfh_off + 30 + fn_len + 1024 + csz - 1
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={lfh_off}-{end}"}), timeout=45) as r:
                lbuf = r.read()
            _, _, _, cm, _, _, _, _, _, flen, xlen = struct.unpack("<IHHHHHIIIHH", lbuf[:30])
            comp = lbuf[30 + flen + xlen : 30 + flen + xlen + csz]
            payload = comp if cm == 0 else zlib.decompress(comp, -zlib.MAX_WBITS)
            out = Path(out_dir) / Path(fname).name
            out.write_bytes(payload)
            return out
        pos += 46 + fn_len + ex_len + cm_len
    raise FileNotFoundError(target_suffix)
```

## 2. CfRadial1/2 Decoding & Real Reader Pitfalls (`xradar`, `netCDF4`, `Py-ART`)

```python
import netCDF4 as nc
import numpy as np
import pyart
import xradar as xd

def open_clean_mobile_sweep(path: str, sweep_key: str = "/sweep_0"):
    dt = xd.io.open_cfradial1_datatree(path)
    sw = dt[sweep_key].to_dataset()

    # Pitfall 1: mobile CfRadial1 files (e.g., DOW8) place 1D latitude/longitude/altitude on root '/',
    # and bad GPS rays (-9999.0 -> NaN) crash dt.xradar.georeference() inside pyproj.CRS!
    with nc.Dataset(path) as ds:
        lat = np.asarray(ds.variables["latitude"][:]).astype(float)
        lon = np.asarray(ds.variables["longitude"][:]).astype(float)
        alt = np.asarray(ds.variables["altitude"][:]).astype(float)
        lat0 = float(np.nanmedian(lat[lat > -900]))
        lon0 = float(np.nanmedian(lon[lon > -900]))
        alt0 = float(np.nanmedian(alt[alt > -900]))

    sw_geo = sw.assign_coords(latitude=lat0, longitude=lon0, altitude=alt0).xradar.georeference()
    radar = pyart.io.read_cfradial(path)  # Keep raw ray time order for Py-ART filters/dealiasing
    return sw, sw_geo, radar
```

Key verified behaviors:
- **`xradar 0.14.0` ray dimension renaming & sorting:** CfRadial's native `('time', 'range')` dimension becomes **`('azimuth', 'range')`** on PPI sweeps (`DOW8 PPI`, `PX-1000`) and **`('elevation', 'range')`** on RHI sweeps (`DOW8 RHI`). Because `xradar` sorts rays by angle while `netCDF4`/`Py-ART` preserve chronological `time` order, sector scans revisiting an azimuth (e.g., `DOW8 PPI 1` turning around `326.04°`) must match rays by **`time`** coordinate rather than azimuth alone (`nc_ray=730` -> `xr_ray=657`).
- **2D CfRadial string/status arrays:** Filter 2D variables using `var.dimensions == ("time", "range") and var.dtype.kind in ("f", "i", "u")` in `netCDF4` so character variables like `sweep_mode` (`sweep × string_length_32`) are skipped cleanly.

## 3. Legacy DORADE (`swp.*`) Format & LROSE Conversion

Neither `xradar 0.14.0` (`open_cfradial1_datatree`..`open_uf_datatree`) nor default `pyart.io` (without external TRMM RSL) natively decodes raw binary **DORADE** sweep files.

1. **Recommended conversion (LROSE `RadxConvert`):**
   ```bash
   RadxConvert -v -outdir ./cfradial -f swp.1100510222807.OU-PRIME.0.9.0_SUR_v011
   ```
   *(Verified in `NCAR/lrose-test/RadxConvert/scripts/run_RadxConvert.raxpol` for batch RaXPol / DORADE -> CfRadial.)*

2. **Lightweight binary header verification in pure Python (`COMM`/`VOLD`/`RADD`/`PARM`/`SWIB`/`RYIB`/`RDAT`):**
   - Each DORADE descriptor begins with a 4-byte ASCII tag and a 32-bit signed block length (usually big-endian `>`, dynamically verify `8 <= blen <= remaining`).
   - Do **not** assume `VOLD` is at byte 0: real files (e.g., **OU-PRIME `swp.1100510222807`**) can begin with a **`COMM`** comment block (`magic = b'COMM\x00\x00\x01\xfc'`) before `VOLD` and `RADD`.
   - In standard 300-byte **`RADD`** blocks, site coordinates sit at offsets **`+80`** (`radar_longitude`, float), **`+84`** (`radar_latitude`, float), **`+88`** (`radar_altitude_km`, float), followed by `eff_unamb_vel` (`+92`), `eff_unamb_range` (`+96`), `num_freq` (`+100`), `num_ip` (`+102`), and `freq1` (`+104`).

## 4. Mobile-Radar QC, Heading Correction, Attenuation & Dealiasing

1. **Truck heading azimuth offset rotation:**
   ```python
   az_true_deg = (az_raw_deg + heading_offset_deg) % 360.0
   r_km = range_m / 1000.0
   el_rad = np.deg2rad(elevation_deg)[:, None]
   az_rad = np.deg2rad(az_true_deg)[:, None]
   x_km = r_km[None, :] * np.cos(el_rad) * np.sin(az_rad)
   y_km = r_km[None, :] * np.cos(el_rad) * np.cos(az_rad)
   ```
   Verify `azimuth_correction` global/ray metadata and cross-check solar spikes or fixed towers (`WRS`/`WSR-88D` or water towers) after setting truck heading.

2. **`GateFilter`-guarded dealiasing vs. dual-PRT velocities:**
   - **Never** run `pyart.correct.dealias_region_based()` on unmasked noisy mobile sweeps (`DOW8 VEL` has `0` masked gates across `1.45M` cells out to `148.7 km`, stalling the solver >300s).
   - **Never** apply single-Nyquist dealiasing (`v_nyq = 15.862 m/s`) to an already **dual-PRT unfolded** field (`DOW8 VEL` contains `±18.50 m/s` from `VS1`/`VL1`), which took `101.13 s` even with `NCP >= 0.3` and created artificial `[-99.39, +111.18] m/s` spikes.
   - **Do** apply `GateFilter` dealiasing on true single-Nyquist folded tornado scans (`PX-1000`, `v_nyq = 15.7068 m/s`):
     ```python
     gf = pyart.filters.GateFilter(radar)
     gf.exclude_masked("VEL")
     gf.exclude_below("DBZ", 5.0)
     dealiased = pyart.correct.dealias_region_based(radar, vel_field="VEL", gatefilter=gf)
     ```
     *(Verified: completed in **`0.72 s`**, unfolding `1,724` gate-to-gate wraps into `[-36.09, +45.87] m/s`.)*

3. **X-band differential phase attenuation, `RHOHV > 1.0`, & Tornado Debris Signatures (TDS):**
   - Estimate cumulative 2-way path attenuation at X-band (`~9.5 GHz`) using clean liquid-rain rays (`DBZ >= 20 dBZ`, `0.95 <= RHOHV <= 1.05`): `A_path_2way ≈ 0.28 * (Φ_DP_far - Φ_DP_near)` (for `PX-1000` Moore EF5, `ΔΦ_DP = 74.13°` implied `~20.76 dB` 2-way X-band attenuation). For quantitative recovery, use ZPHI / `K_DP`-constrained specific attenuation (`pyart.correct.calculate_attenuation`).
   - Unclipped `RHOHV` calibration offsets produce values `> 1.0` (`52,836` gates in `PX-1000` Moore EF5 up to `7.571`); clip display to `[0.3, 1.02]` while excluding `< 0.7` (`258,816 / 271,732` retained) for noise removal and reserving **`DBZ >= 40 dBZ` with `0.2 <= RHOHV < 0.75`** near a velocity couplet as **TDS** candidates (`573` gates in `PX-1000` scan).
   - For multi-radar dual-Doppler synthesis (`PyDDA`, `CEDRIC`) between mobile trucks (e.g., DOW6 + DOW7 + COW), mask baseline lobes where the beam crossing angle is `< 30°` or `> 150°` and interpolate mobile scans only across tight synchronized volume times (< 60 s for tornado studies).

## 5. Tested Display & Plotting Recipes (`Py-ART 2.3.0` + `Matplotlib`)

In **`Py-ART 2.3.0`**, importing `pyart` registers radar colormaps directly under **`"NWSRef"`, `"NWSVel"`, `"RefDiff"`, `"HomeyerRainbow"`, `"ChaseSpectral"`, `"NWS_CC"`, `"NWS_SPW"`** (no `pyart_` prefix, and **`pyart.graph.cm` raises `ModuleNotFoundError`**).

### A. 4-Panel Dual-Pol PPI with Range Rings
```python
import matplotlib.pyplot as plt
import numpy as np

az = np.deg2rad(sw["azimuth"].values.astype(float))
el = np.deg2rad(sw["elevation"].values.astype(float))
r_km = sw["range"].values.astype(float) / 1000.0
az_g, r_g = np.meshgrid(az, r_km, indexing="ij")
x_km = r_g * np.cos(el[:, None]) * np.sin(az_g)
y_km = r_g * np.cos(el[:, None]) * np.cos(az_g)

fig, axes = plt.subplots(2, 2, figsize=(12, 10), constrained_layout=True)
specs = [
    ("DBZ", "NWSRef", -10, 70),
    ("VEL", "NWSVel", -25, 25),
    ("ZDR", "RefDiff", -4, 6),
    ("RHOHV", "HomeyerRainbow", 0.3, 1.02),
]
for ax, (field, cmap, vmin, vmax) in zip(axes.ravel(), specs):
    arr = np.clip(sw[field].values, 0.0, 1.05) if field == "RHOHV" else sw[field].values
    pcm = ax.pcolormesh(x_km, y_km, arr, cmap=cmap, vmin=vmin, vmax=vmax, shading="auto")
    for rr in [10, 20, 30, 40]:
        ax.add_patch(plt.Circle((0, 0), rr, color="0.45", fill=False, lw=0.6, ls="--"))
    ax.plot(0, 0, "k+", ms=7)
    ax.set(aspect="equal", xlim=(-45, 45), ylim=(-45, 45), xlabel="East-West (km)", ylabel="North-South (km)")
    ax.set_title(f"{field} ({sw[field].attrs.get('units', '')})")
    fig.colorbar(pcm, ax=ax, shrink=0.85)
fig.savefig("/tmp/dualpol_4panel.png", dpi=150)
```

### B. 2-Panel RHI Vertical Cross-Section (4/3 Effective Earth Radius)
```python
r_km = sw_rhi["range"].values.astype(float) / 1000.0
el_rad = np.deg2rad(sw_rhi["elevation"].values.astype(float))
el_g, r_g = np.meshgrid(el_rad, r_km, indexing="ij")
Re_km = 6371.0 * (4.0 / 3.0)
horiz_km = r_g * np.cos(el_g)
height_km = np.sqrt(r_g**2 + Re_km**2 + 2.0 * r_g * Re_km * np.sin(el_g)) - Re_km

fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True, constrained_layout=True)
for ax, (field, cmap, vmin, vmax) in zip(axes, [("DBZHC", "NWSRef", -10, 65), ("VEL", "NWSVel", -25, 25)]):
    pcm = ax.pcolormesh(horiz_km, height_km, sw_rhi[field].values, cmap=cmap, vmin=vmin, vmax=vmax, shading="auto")
    ax.set(ylim=(0, 15), xlim=(0, 60), ylabel="Height AGL (km)", title=f"{field} ({sw_rhi[field].attrs.get('units', '')})")
    fig.colorbar(pcm, ax=ax, shrink=0.9)
axes[-1].set_xlabel("Horizontal Range Along Fixed Azimuth (km)")
fig.savefig("/tmp/rhi_2panel.png", dpi=150)
```

For rapid-scan tornado zoom plots (`-5..+5 km` or `-15..+15 km` around the mesocyclone), loop over consecutive timestamps, keep `xlim`/`ylim` fixed in ground-relative Earth coordinates (adding vehicle GPS `dx_km, dy_km` relative to a fixed tornado anchor when the radar truck moves between scans), and render sorted PNG frames with timestamp/beam-height subtitles.
