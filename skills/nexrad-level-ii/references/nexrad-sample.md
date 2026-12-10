# NEXRAD archive check

Use the KTLX Archive II volume from **2024-05-07 02:11:23 UTC**. Its SHA-256 is `ff49ea812d6a4cf8ce313d069baa498b946eea57af4a965e5521c724f75b54ce`. Use native elevation number `2` and azimuth number `5`, roughly **158.178°**, which have zero-based sweep and ray indices `1, 4` in the sample reader. Confirm how another reader groups sweeps and rays before reusing those indices. [Exact KTLX archived volume](https://unidata-nexrad-level2.s3.amazonaws.com/2024/05/07/KTLX/KTLX20240507_021123_V06)

| Moment | Zero-based gate | Expected value or status |
| --- | ---: | --- |
| `VEL` | 0 | **−7.5 m/s** at **2,125 m** slant range |
| `VEL` | 69 | **+23.0 m/s** at **19,375 m** slant range |
| `VEL` | 282 | Range folded |
| `VEL` | 370 | Below threshold |
| `REF` | 365 | Valid **0 dBZ** |

MetPy's Level2File is one existing reader for the file structure and geometry. Check the flag handling of the version you use. The Archive II specification defines the below-threshold and range-folded states for the applicable moments. [MetPy Level2File](https://unidata.github.io/MetPy/latest/api/generated/metpy.io.Level2File.html) · [NOAA Archive II format](https://www.roc.noaa.gov/public-documents/icds/2620075A_ICD_for_SPG_to_Archive_II_User_Bld_11.pdf#page=32)


## Live-chunk completeness check (`unidata-nexrad-level2-chunks`, Dec 9, 2026)

- **Endpoint checked**: Listed `https://unidata-nexrad-level2-chunks.s3.amazonaws.com/?list-type=2&prefix=KTLX/` (`KTLX/` held `200` recent chunks alongside numbered active/completed volume prefixes `KTLX/113/`, `KTLX/147/`–`KTLX/152/`, `KTLX/160/`).
- **Completeness verification (`KTLX/160/`)**:
  - Prefix returned **`55` sequential chunks** spanning `20261207-012632-001-S` (volume start marker **`-S`**, containing the `AR2V` header + VCP metadata), intermediate radial chunks **`-002-I` .. `-054-I`**, through **`20261207-012632-055-E`** (volume end marker **`-E`**).
  - **Gap/completeness check rule**: Confirm both `-001-S` and `-E` exist AND there are zero missing chunk numbers between `1` and `N` before assembling bytes in chunk-index order for `Level2File`; an in-progress volume missing `-E` yields truncated upper tilts.

### Chunk naming and real-time assembly rules

- **General naming** (AWS open-data documentation): `<SITE>/<VOLUME_ID>/<YYYYMMDD-HHMMSS>-<SEQ>-<TYPE>`, with `<SITE>` the 4-letter station, `<VOLUME_ID>` the volume counter cycling `0`-`999`, `<YYYYMMDD-HHMMSS>` the volume start time repeated on every chunk of that volume, `<SEQ>` the 3-digit chunk counter starting at `001`, and `<TYPE>` the marker: `S` start (carries the `AR2V` volume header and VCP metadata), `I` intermediate, `E` end. The chunk feed uses bzip2 compression and is documented on ICD page B-1; the network produces roughly `1,200` chunks per hour, so a site prefix can hold chunks from several active and recently completed volumes at once.
- **Gap detection for real-time assembly** (generalizing the `KTLX/160/` check above):
  1. List the volume prefix and parse `<SEQ>` and `<TYPE>` from each key.
  2. Missing `-001-S`: the volume header and VCP metadata are absent — do not assemble; wait for the start chunk or use the previous complete volume.
  3. Missing intermediate `<SEQ>` between `1` and `N`: radial data loss — the assembled file will lack rays in one or more tilts; report the missing chunk numbers and the affected tilts instead of a complete volume.
  4. Missing `-E` with no newer volume ID yet: the volume is in progress — assemble only if the request tolerates truncated upper tilts, and re-check before treating the volume as complete.
  5. Duplicate `<SEQ>`: keep the last write.
  6. Concatenate the chunk objects in `<SEQ>` order and pass the joined bytes to the reader (`Level2File`, or Py-ART `read_nexrad_archive`), then verify the volume covers the expected elevations.
- **Complete archived volumes and bucket migration.** Once a volume finishes, the authoritative complete object appears in `s3://unidata-nexrad-level2/<YYYY>/<MM>/<DD>/<SITE>/<SITE><YYYYMMDD>_<HHMMSS>_V06` (the checked KTLX volume above is one). The AWS registry page records that the Level II archive moved to `unidata-nexrad-level2` (new-object notifications on `arn:aws:sns:us-east-1:684042711724:NewNEXRADLevel2Archive`), and that the original `noaa-nexrad-level2` bucket and its SNS topic are deprecated and no longer available since **September 1, 2025** — do not build new archive pipelines against the old bucket. Use the chunks bucket only when latency matters; prefer the archived object once it exists. [AWS NEXRAD open-data docs](https://github.com/awslabs/open-data-docs/tree/main/docs/noaa/noaa-nexrad) · [NEXRAD on AWS registry](https://registry.opendata.aws/noaa-nexrad/)

For radial velocity dealiasing (`KTLX20240507_021123_V06` `0.49°` Nyquist `28.00 m/s` fold `-21.0 -> +17.5 -> -38.5 m/s`), VAD wind profiles (`17.61 m/s @ 182.1°`), and polar-to-grid mapping preserving `0.0 dBZ`, see [ODIM radar volumes](../../odim-radar-volumes/SKILL.md).

## Message 31 dual-polarization moments (`ZDR`, `RHOHV`/`CC`, `PHI_DP`)

Each Message 31 radial carries its moments in per-moment data blocks: `DREF` (reflectivity), `DVEL` (velocity), `DSW` (spectrum width), `DZDR` (differential reflectivity), `DRHO` (correlation coefficient, `RHOHV`/`CC`), `DPHI` (differential phase, `PHI_DP`), and `DCFP` (clutter-filter power in newer builds). Every block header carries its own geometry and scaling: the number of gates, the range to the center of the first gate, the gate spacing, the `TOVER` overlay threshold, the SNR threshold for valid data, control flags, the data word size (8 or 16 bits per gate), and the **`Scale`** and **`Offset`** floats used to unpack that moment. [NOAA Archive II format](https://www.roc.noaa.gov/public-documents/icds/2620075A_ICD_for_SPG_to_Archive_II_User_Bld_11.pdf#page=32)

- **Scale/offset unpacking with flag preservation.** Per-gate integer codes `0` and `1` are reserved: `0` means the received signal was **below threshold** (failed the block's SNR cutoff) and `1` means **range folded** (overlaid and removed). Valid data runs from code `2` to the word-size maximum, unpacked as `physical = code * Scale + Offset` with the block's own constants. Never let the `0`/`1` codes pass through the scaling, and check whether the reader already collapsed them — the verified `VEL` decode above (range folded at gate 282, below threshold at gate 370, valid `0 dBZ` at `REF` gate 365) exercises the same encoding the dual-pol moments use. **Implementation note (`MetPy 1.7.1`, verified Dec 10, 2026):** `Level2File.sweeps[s][ray][4]` keys are **`bytes` (`b'REF'`, `b'ZDR'`, `b'RHO'`, `b'PHI'`, `b'VEL'`, `b'SW'`, `b'CFP'`)**, and in WSR-88D split cuts **`sweep 0`** (surveillance PRF) holds dual-pol `b'REF'`/`b'ZDR'`/`b'RHO'`/`b'PHI'`/`b'CFP'`, whereas **`sweep 1`** (Doppler PRF at the same elevation) holds `b'REF'`/`b'VEL'`/`b'SW'`.

### Verified Dual-Pol Decode (`KTLX20240507_021123_V06`, `2026-12-10T04:18Z`, `MetPy 1.7.1`)

- **`sweep 0` (`VolHdr V06`, `23` sweeps, `720` rays):** `REF` (`2.125 km` first gate, `0.25 km` spacing, `1,832` gates) and `ZDR`/`RHO`/`PHI` (`2.125 km` first gate, `0.25 km`, `1,192` gates).
- **Fixed gate check (`sweep 0, ray 4, gate 69`):** **`REF = 18.0000 dBZ`**, **`ZDR = 2.3750 dB`**, **`RHO = 0.5917`**, **`PHI = 103.3109°`**.
- **TDS screen (`RHO < 0.80 & REF > 45.0 dBZ` across all `720` rays of `sweep 0`):** Detected **`198` candidate gates** (first gate at `(ray 494, gate 781)`: `REF = 49.0 dBZ`, `RHO = 0.7983`, `ZDR = 3.0 dB`).
- **Dual-pol sanity and `PHI_DP` unfolding.** In light uniform rain expect `ZDR` near `0 dB` and `RHOHV` near `0.97`-`1.0`; a collocated `RHOHV` drop with high `REF` at low tilts needs a debris or non-meteorological explanation. `PHI_DP` accumulates along the ray: subtract the near-radar system phase (the flat initial segment) before computing phase slopes, keep the accumulated phase monotonic (handle any `360°` wrap explicitly), and treat noisy below-threshold segments as breaks in the cumulative sum rather than interpolating through them. Report any unfolding applied before deriving `KDP`.
- **Tornado debris signature (TDS) screen.** As a documented rule of thumb, flag a TDS candidate where `RHOHV` (`CC`) < `0.80` (some studies use < `0.85`) is collocated with high `REF` (debris cores are commonly > `45-50 dBZ` on the lowest tilts below the melting layer) and a co-located velocity couplet (`ROT` from the mesocyclone or rotational-velocity products). Confirm with tilt-to-tilt continuity, and note the false positives: ground clutter, biological targets, and melting snow also depress `CC`, and skill degrades with range. Report the screen's inputs, not a detection.

### Py-ART / xradar dual-pol inspection

```python
import pyart

radar = pyart.io.read_nexrad_archive("KTLX20240507_021123_V06")
print(sorted(radar.fields))
# ['cross_correlation_ratio', 'differential_phase', 'differential_reflectivity',
#  'reflectivity', 'spectrum_width', 'velocity', ...]

slices = radar.get_slice(1)  # one elevation cut, zero-based (native elevation 2 here)
cc  = radar.fields["cross_correlation_ratio"]["data"][slices]   # RHOHV / CC
ref = radar.fields["reflectivity"]["data"][slices]
zdr = radar.fields["differential_reflectivity"]["data"][slices]

tds = (cc < 0.80) & (ref > 45.0)  # TDS screen; interpret with the couplet and tilt context
print(int(tds.sum()), "gates meet the CC<0.80 + REF>45 dBZ screen on this cut")
```

Masked points in Py-ART indicate data not collected, below threshold, or range folded — when the request depends on distinguishing those states, recover them from the raw `0`/`1` codes per the SKILL step above. For xarray-style access, Py-ART 2.x integrates xradar (see its user guide), and `xradar.io.Xradar` wraps a Py-ART radar as an xarray DataTree; confirm the supported API against your installed versions. [Py-ART user guide](https://arm-doe.github.io/pyart/userguide/overview.html)