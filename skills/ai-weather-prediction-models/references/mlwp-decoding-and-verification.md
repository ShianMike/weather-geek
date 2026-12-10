# MLWP Decoding and Verification

Practical decoding recipes for AI-model output and the physics-aware verification that must accompany any AI skill claim. Recipes are `Documented` (built from the verified route layouts in [MLWP sources and catalog](mlwp-sources-and-catalog.md)); binary decodes are **Replay pending**.

## 1. GRIB2 subsetting and decoding

### 1.1 NCEP `.idx` byte-range filtering (AIGFS / AIGEFS / HGEFS)

NOMADS AI-NWP files carry wgrib2-style `.idx` inventories (`msg#:byteoffset:d=<init>:<PARAM>:<level>:<type>:`). Fetch only the messages you need:

```python
import re, requests

def parse_idx(text):
    inv = []
    for line in text.splitlines():
        m = re.match(r"(\d+):(\d+):d=(\d+):([^:]+):([^:]+):([^:]+):", line)
        if m:
            inv.append({"msg": int(m.group(1)), "offset": int(m.group(2)),
                        "param": m.group(4), "level": m.group(5), "typ": m.group(6)})
    return inv

url = ("https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/"
       "aigfs.20261209/00/model/atmos/grib2/aigfs.t00z.pres.f000.grib2")
inv = parse_idx(requests.get(url + ".idx", timeout=60).text)
want = [i for i in inv if i["param"] == "HGT" and i["level"] == "500 mb"][0]
nxt = inv[want["msg"]]                      # next message start = end of this one
r = requests.get(url, headers={"Range": f"bytes={want['offset']}-{nxt['offset'] - 1}"}, timeout=60)
assert len(r.content) == nxt["offset"] - want["offset"]
```

Decode the slice with `cfgrib`/`eccodes` (`backend_kwargs={"indexpath": ""}` for slice files). Cross-check the returned GRIB2 parameter/level against the `idx` line, and the byte length against `Content-Range`. The same pattern applies to AIGEFS members and HGEFS `avg`/`spr` products.

### 1.2 AIFS selection with `ecmwf-opendata`

AIFS `.index` files are JSON lines whose fields are the selection keys: `"date"`, `"time"`, `"stream"` (`oper`/`enfo`), `"type"` (`fc`/`cf`/`pf`), `"step"`, `"levtype"` (`pl`/`sfc`/`sol`), `"levelist"`, `"param"`, and — for ensemble perturbed files — `"number"`. The client mirrors those keys (`Documented`; verify kwarg behavior on the hosted run):

```python
from ecmwf.opendata import Client

client = Client(source="https://data.ecmwf.int/forecasts")
# AIFS single 2t at step 6 h:
client.retrieve(request={"date": "20261209", "time": "1200", "stream": "oper", "type": "fc",
                         "step": "6", "param": "2t", "target": "aifs_2t_6h.grib2"})
# AIFS ensemble: pick cf (control) or pf (perturbed stack; filter "number" from the .index)
```

Step & level layout (verified ranges in the catalog): AIFS single `0..360 h`; AIFS ENS `cf`/`pf` `0..360 h` with `50` perturbed members stacked per `pf` file. Confirm the exact pressure-level list (`levelist`) from the `.index` of the cycle in hand before subsetting — do not assume the IFS HRES level stack.

### 1.3 Research archives

```python
# WeatherBench 2 (Zarr, anonymous GCS; follow the zarr>=3 rules from the ERA5 skill)
import xarray as xr
ds = xr.open_zarr("gs://weatherbench2/datasets/graphcast/2020/"
                  "date_range_2019-11-16_2021-02-01_12_hours.zarr",
                  chunks=None, storage_options={"token": "anon"})
# rollout leads: prediction_timedelta; reference: hres/era5 stores in the same bucket

# NOAA OAR MLWP (S3 NetCDF; per-cycle file, leads f000..f240 at 6 h)
import s3fs, xarray as xr
s3 = s3fs.S3FileSystem(anon=True)
key = "noaa-oar-mlwp-data/FOUR_v200_GFS/2026/1209/FOUR_v200_GFS_2026120900_f000_f240_06.nc"
with s3.open(key, "rb") as f:
    ds = xr.open_dataset(f, engine="h5netcdf")   # confirm variable names on the hosted decode
```

## 2. Physical and verification pitfalls

### 2.1 Double penalty and spectral smoothing

AI forecasts are trained against smooth analysis targets, which rewards **spectrally smoothed, low-amplitude** predictions: a blurred field can beat a sharp-but-slightly-displaced NWP field in RMSE/ACC while being physically worse. Consequences when verifying:

- **Headline inflation**: deterministic RMSE/ACC at medium-to-long leads improves partly because the effective resolution of the AI field decays (energy at high wavenumbers is under-predicted), not because the weather is better predicted. This is the "double-penalty evasion" effect — smooth fields dodge the penalty NWP pays for misplaced sharp gradients.
- **Extremes and gradients suffer**: the same smoothing under-predicts fronts, jet streak edges, convective gradients, and tail events. Always complement RMSE/ACC with gradient or extreme-oriented metrics.
- **Documented comparisons**: published studies compare the spectral tails of `GraphCast`/`AIFS` against `IFS HRES` (AI forecasts fall off faster at high wavenumbers while maintaining excellent large-scale scores). Reproduce the spectrum comparison rather than quoting a number — compute, don't copy.

Practical checks (fixed input, hosted):

1. **Power spectrum**: per latitude circle, compute zonal wavenumber spectra (`numpy.fft` along longitude, average over latitudes weighted by `cos(lat)`), for forecast and reference (ERA5/HRES) at the same valid time; plot the ratio versus wavenumber and lead. Use the WeatherBench 2 `hres`/`era5` stores as the reference for research rollouts.
2. **Gradient decay**: mean `|∇T|` or `|∇u|` ratio (forecast/reference) at each lead — a direct smoothing indicator.
3. **Threshold contingency**: POD/FAR/CSI for a 99th-percentile wind or precipitation threshold (compute the climatology percentile from the reference, not the forecast).

### 2.2 Probabilistic verification (AIFS ENS, AIGEFS, HGEFS, GenCast)

- **CRPS** for the ensemble against the analysis target; report the raw CRPS **and** the decomposition (spread/error) or the CRPS skill score versus climatology. For AIFS ENS, remember the `pf` file stacks all `50` members (`"number": "1".."50"` in the index) — build the member axis from the index, not from file count.
- **Quantile verification**: for extremes, compare predicted quantiles against observed quantiles (Q-Q) at fixed probability levels (`90th`, `99th`); smoothed ensembles under-disperse at the tails and collapse toward the mean at longer leads.
- **Reliability**: calibration diagrams for threshold probabilities (member-fraction bin vs observed frequency). See [forecast verification and skill scores](../../forecast-verification-and-skill-scores/SKILL.md) for scorecard conventions (`hres_vs_era5`, `graphcast_vs_era5` benchmarks) and [ensemble forecasts and probabilities](../../ensemble-forecasts-and-probabilities/SKILL.md) for member/statistic handling.

### 2.3 Conservation and mass/moisture caveats

- Autoregressive rollouts do **not** conserve mass, moisture, or energy by construction: long-lead accumulations (`tp`), column water vapor, and multi-step drift can accumulate systematic bias. Check global integrals (area-weighted with `cos(lat)`, or native cell areas) of the field in question across the rollout and report the drift.
- Precipitation semantics differ by archive: AIGFS `sfc` files carry `APCP:0-6 hour acc fcst` per lead (interval analysis, not cumulative — never difference across leads); WeatherBench 2 stores carry `total_precipitation_6hr`/`_24hr` with their own windows; OAR MLWP files encode leads `f000..f240` in one file. Match accumulation windows before comparing any two of them.
- Pressure-level (hydrostatic) architectures mean derived quantities (e.g., surface pressure implied by the level stack) should be cross-checked, not assumed.

### 2.4 Initial-condition provenance

When evaluating open weights (GraphCast, GenCast, Pangu, Aurora, FourCastNet, WeatherNext), record the initialization source and match the verification target to it: ERA5-initialized research rollouts verify naturally against ERA5, while operationally initialized runs (GFS/IFS) should be verified against the corresponding operational analysis or an independent source. Cross-family "model X beats model Y" claims that mix initialization sources are not comparable without this label. ERA5 access recipes live in [ERA5 reanalysis data](../../era5-reanalysis-data/SKILL.md); ML emulation against a simulator reference is covered by [STRATA and SCREAM data](../../strata-scream-data/SKILL.md).

## 3. Verification checklist (per claim)

1. **Object identity**: cycle, stream, member/statistic, lead, valid time, grid; byte-range integrity for subset fetches.
2. **Decode correctness**: parameter/level/units cross-checked against the `.idx`/`.index` line; grid orientation and `0.25°` geometry confirmed.
3. **Score set**: RMSE/ACC always accompanied by at least one of (power-spectrum ratio, gradient ratio, threshold contingency, CRPS, Q-Q) with the target analysis named.
4. **Conservation**: drift of the relevant integral across the rollout stated for long-lead claims.
5. **Evidence level**: `Documented` vs `Endpoint checked` vs `Sample checked` vs `Decoded`, with check times; replay commands recorded for every `Decoded` number.
