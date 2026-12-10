"""Inspect and sample ODIM_H5 (H5rad 2.x) PVOL, SCAN, and COMP HDF5 radar files.

Optional HDF5 backends (netCDF4 or h5py) are imported lazily inside runtime
functions so CLI discovery and --help succeed without optional dependencies.
"""

import re
from contextlib import contextmanager
from math import isfinite, isinf, isnan
from pathlib import Path


DATASET_NAME_PATTERN = re.compile(r"^dataset(\d+)$")
DATA_NAME_PATTERN = re.compile(r"^data(\d+)$")
ODIM_CONVENTIONS_PATTERN = re.compile(r"ODIM_H5/V(\d+)_(\d+)", re.IGNORECASE)
H5RAD_VERSION_PATTERN = re.compile(r"H5rad\s+(\d+)\.(\d+)", re.IGNORECASE)


def _decode_scalar(value):
    """Normalize numpy/HDF5 scalars and byte strings into plain Python objects."""
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace").rstrip("\x00")
    if type(value).__module__.startswith("numpy"):
        if getattr(value, "ndim", 0) == 0:
            return _decode_scalar(value.item())
        items = [_decode_scalar(item) for item in value.tolist()]
        return items[0] if len(items) == 1 else items
    if isinstance(value, (list, tuple)):
        items = [_decode_scalar(item) for item in value]
        return items[0] if len(items) == 1 else items
    return value


def _json_safe(value):
    """Convert non-finite floats so json.dumps(..., allow_nan=False) succeeds."""
    if isinstance(value, float):
        if isnan(value):
            return "NaN"
        if isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, dict):
        return {str(key): _json_safe(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _parse_odim_version(conventions, what_attrs):
    """Verify ODIM_H5 / H5rad 2.x convention or version string and return (major, minor)."""
    if isinstance(conventions, str):
        match = ODIM_CONVENTIONS_PATTERN.search(conventions)
        if match:
            major, minor = int(match.group(1)), int(match.group(2))
            if major == 2:
                return major, minor
    what_version = what_attrs.get("version")
    if isinstance(what_version, str):
        match = H5RAD_VERSION_PATTERN.search(what_version)
        if match:
            major, minor = int(match.group(1)), int(match.group(2))
            if major == 2:
                return major, minor
    raise ValueError(
        "file does not declare an ODIM H5rad 2.x convention or version "
        f"(Conventions={conventions!r}, what.version={what_version!r})"
    )


def _match_flag(raw_value, flag_value, dtype_kind, itemsize):
    """Return True if raw_value matches an ODIM nodata/undetect flag code."""
    if flag_value is None or isinstance(flag_value, str):
        return False
    if isinstance(raw_value, float) and isinstance(flag_value, float):
        if isnan(raw_value) and isnan(flag_value):
            return True
        if isinf(raw_value) and isinf(flag_value):
            return (raw_value > 0) == (flag_value > 0)
    if isinstance(flag_value, float) and (isnan(flag_value) or isinf(flag_value)):
        if isinstance(raw_value, (int, float)):
            return (isnan(raw_value) and isnan(flag_value)) or (
                isinf(raw_value) and isinf(flag_value) and (raw_value > 0) == (flag_value > 0)
            )
        return False
    if raw_value == flag_value:
        return True
    if (
        dtype_kind == "u"
        and isinstance(raw_value, int)
        and isinstance(flag_value, (int, float))
        and isfinite(flag_value)
        and float(flag_value).is_integer()
        and flag_value < 0
    ):
        mask = (1 << (itemsize * 8)) - 1
        return raw_value == (int(flag_value) & mask)
    return False


class _NetCDF4Adapter:
    backend_name = "netCDF4"

    def __init__(self, ds):
        self._ds = ds

    def root_attrs(self):
        return {name: _decode_scalar(self._ds.getncattr(name)) for name in self._ds.ncattrs()}

    def group_names(self, path=""):
        grp = self._ds if not path else self._resolve_group(path)
        return list(grp.groups.keys()) if grp is not None else []

    def _resolve_group(self, path):
        curr = self._ds
        for part in path.strip("/").split("/"):
            if not part:
                continue
            if part not in curr.groups:
                return None
            curr = curr.groups[part]
        return curr

    def group_attrs(self, path):
        grp = self._resolve_group(path)
        if grp is None:
            return None
        return {name: _decode_scalar(grp.getncattr(name)) for name in grp.ncattrs()}

    def dataset_info(self, path):
        grp = self._resolve_group(path)
        if grp is None or "data" not in grp.variables:
            return None
        var = grp.variables["data"]
        return list(var.shape), str(var.dtype)

    def read_cell(self, path, row, col):
        grp = self._resolve_group(path)
        if grp is None or "data" not in grp.variables:
            raise ValueError(f"missing 'data' array under {path}")
        var = grp.variables["data"]
        var.set_auto_maskandscale(False)
        if var.ndim != 2:
            raise ValueError(f"expected 2D data array under {path}, got {var.ndim}D")
        rows, cols = var.shape
        if not (0 <= row < rows and 0 <= col < cols):
            raise ValueError(f"cell ({row}, {col}) is outside the {rows} by {cols} grid")
        val = var[row, col]
        raw = val.item() if hasattr(val, "item") else val
        return raw, var.dtype.kind, var.dtype.itemsize


class _H5pyAdapter:
    backend_name = "h5py"

    def __init__(self, handle):
        self._handle = handle

    def root_attrs(self):
        return {name: _decode_scalar(val) for name, val in self._handle.attrs.items()}

    def group_names(self, path=""):
        grp = self._handle if not path else self._handle.get(path)
        if grp is None or not hasattr(grp, "keys"):
            return []
        return [key for key in grp.keys() if hasattr(grp[key], "keys")]

    def group_attrs(self, path):
        grp = self._handle.get(path)
        if grp is None:
            return None
        return {name: _decode_scalar(val) for name, val in grp.attrs.items()}

    def dataset_info(self, path):
        grp = self._handle.get(path)
        if grp is None or "data" not in grp:
            return None
        dset = grp["data"]
        return list(dset.shape), str(dset.dtype)

    def read_cell(self, path, row, col):
        grp = self._handle.get(path)
        if grp is None or "data" not in grp:
            raise ValueError(f"missing 'data' array under {path}")
        dset = grp["data"]
        if dset.ndim != 2:
            raise ValueError(f"expected 2D data array under {path}, got {dset.ndim}D")
        rows, cols = dset.shape
        if not (0 <= row < rows and 0 <= col < cols):
            raise ValueError(f"cell ({row}, {col}) is outside the {rows} by {cols} grid")
        val = dset[row, col]
        raw = val.item() if hasattr(val, "item") else val
        return raw, dset.dtype.kind, dset.dtype.itemsize


@contextmanager
def _open_odim_backend(path):
    """Lazily import netCDF4 or h5py at runtime and yield a unified HDF5 adapter."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"ODIM file not found: {path}")

    netcdf4_exc = None
    try:
        from netCDF4 import Dataset
    except ImportError as exc:
        netcdf4_exc = exc
        Dataset = None

    if Dataset is not None:
        try:
            with Dataset(path, "r") as ds:
                yield _NetCDF4Adapter(ds)
                return
        except OSError as exc:
            raise OSError(f"cannot open ODIM HDF5 file {path}: {exc}") from exc

    try:
        import h5py
    except ImportError as exc:
        raise ValueError(
            "ODIM HDF5 inspection requires netCDF4 or h5py; see skills/weather-data-toolkit/requirements.txt"
        ) from (netcdf4_exc or exc)

    try:
        with h5py.File(path, "r") as handle:
            yield _H5pyAdapter(handle)
    except OSError as exc:
        raise OSError(f"cannot open ODIM HDF5 file {path}: {exc}") from exc


def _sorted_numbered_groups(names, pattern):
    matched = []
    for name in names:
        m = pattern.fullmatch(name)
        if m:
            matched.append((int(m.group(1)), name))
    matched.sort(key=lambda item: item[0])
    return [name for _, name in matched]


def _normalize_dataset_selector(dataset):
    if dataset is None:
        return None
    text = str(dataset).strip()
    if text.isdigit():
        return f"dataset{int(text)}"
    return text


def _pick_attr(key, *sources, default=None):
    for src in sources:
        if src and key in src:
            return src[key]
    return default


def _as_float(value, default=None):
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def inspect_odim(path, *, dataset=None, quantity=None, row=None, col=None):
    """Inspect an ODIM_H5 (H5rad 2.x) PVOL, SCAN, or COMP file and optionally decode a cell."""
    if (row is None) != (col is None):
        raise ValueError("supply both --row and --col to decode a sample")

    selected_dataset = _normalize_dataset_selector(dataset)
    selected_quantity = quantity.strip().upper() if quantity is not None else None

    with _open_odim_backend(path) as reader:
        root_attrs = reader.root_attrs()
        root_what = reader.group_attrs("what")
        root_where = reader.group_attrs("where") or {}
        if root_what is None:
            raise ValueError("file lacks a root /what ODIM metadata group")

        conventions = root_attrs.get("Conventions")
        major, minor = _parse_odim_version(conventions, root_what)
        object_type = root_what.get("object")
        if object_type not in ("PVOL", "COMP", "SCAN"):
            raise ValueError(f"unsupported ODIM object type {object_type!r}; expected PVOL, COMP, or SCAN")

        dataset_names = _sorted_numbered_groups(reader.group_names(), DATASET_NAME_PATTERN)
        if not dataset_names:
            raise ValueError("ODIM file contains no dataset1..N groups")

        datasets_meta = []
        raw_encoding_lookup = {}

        for ds_name in dataset_names:
            ds_what = reader.group_attrs(f"{ds_name}/what") or {}
            ds_where = reader.group_attrs(f"{ds_name}/where") or {}
            data_names = _sorted_numbered_groups(reader.group_names(ds_name), DATA_NAME_PATTERN)

            quantities_list = []
            for data_name in data_names:
                data_path = f"{ds_name}/{data_name}"
                d_what = reader.group_attrs(f"{data_path}/what") or {}
                q_name = _pick_attr("quantity", d_what, ds_what, root_what)
                gain = _as_float(_pick_attr("gain", d_what, ds_what, root_what), 1.0)
                offset = _as_float(_pick_attr("offset", d_what, ds_what, root_what), 0.0)
                nodata_raw = _pick_attr("nodata", d_what, ds_what, root_what)
                undetect_raw = _pick_attr("undetect", d_what, ds_what, root_what)
                info = reader.dataset_info(data_path)
                shape, dtype = info if info is not None else (None, None)

                raw_encoding_lookup[(ds_name, data_name)] = {
                    "quantity": str(q_name) if q_name is not None else None,
                    "gain": gain,
                    "offset": offset,
                    "nodata": nodata_raw,
                    "undetect": undetect_raw,
                    "shape": shape,
                    "dtype": dtype,
                }
                quantities_list.append(
                    {
                        "group": data_name,
                        "quantity": q_name,
                        "shape": shape,
                        "dtype": dtype,
                        "gain": gain,
                        "offset": offset,
                        "nodata": _json_safe(nodata_raw),
                        "undetect": _json_safe(undetect_raw),
                    }
                )

            ds_entry = {
                "name": ds_name,
                "what": _json_safe(ds_what),
                "where": _json_safe(ds_where),
                "quantities": quantities_list,
            }
            if object_type in ("PVOL", "SCAN"):
                elangle = _as_float(ds_where.get("elangle"))
                rstart = _as_float(ds_where.get("rstart"))
                rscale = _as_float(ds_where.get("rscale"))
                ds_entry["elangle_deg"] = elangle
                ds_entry["nbins"] = ds_where.get("nbins")
                ds_entry["nrays"] = ds_where.get("nrays")
                ds_entry["rstart"] = rstart
                ds_entry["rstart_units"] = "m" if (major, minor) >= (2, 4) else "km"
                ds_entry["rscale_m"] = rscale
            datasets_meta.append(ds_entry)

        if selected_dataset is not None and selected_dataset not in dataset_names:
            raise ValueError(f"dataset {selected_dataset!r} not found (available: {', '.join(dataset_names)})")

        if selected_quantity is not None:
            ds_scope = [selected_dataset] if selected_dataset else dataset_names
            if not any(
                (q["quantity"] or "").upper() == selected_quantity
                for ds_item in datasets_meta
                if ds_item["name"] in ds_scope
                for q in ds_item["quantities"]
            ):
                raise ValueError(f"quantity {selected_quantity!r} not found in requested dataset scope")

        sample = None
        if row is not None:
            target_ds_name = selected_dataset or dataset_names[0]
            target_ds_entry = next(item for item in datasets_meta if item["name"] == target_ds_name)
            candidates = [
                (q["group"], raw_encoding_lookup[(target_ds_name, q["group"])])
                for q in target_ds_entry["quantities"]
            ]
            if selected_quantity is not None:
                matching = [
                    item for item in candidates
                    if (item[1]["quantity"] or "").upper() == selected_quantity
                ]
                if not matching:
                    avail = [item[1]["quantity"] for item in candidates]
                    raise ValueError(f"quantity {selected_quantity!r} not found in {target_ds_name} (available: {avail})")
                target_data_name, enc = matching[0]
            elif len(candidates) == 1:
                target_data_name, enc = candidates[0]
            else:
                avail = [item[1]["quantity"] for item in candidates]
                raise ValueError(
                    f"{target_ds_name} has multiple quantities ({avail}); specify --quantity"
                )

            raw_val, dtype_kind, itemsize = reader.read_cell(f"{target_ds_name}/{target_data_name}", row, col)
            gain = enc["gain"]
            offset = enc["offset"]
            nodata_raw = enc["nodata"]
            undetect_raw = enc["undetect"]

            if _match_flag(raw_val, nodata_raw, dtype_kind, itemsize):
                status = "nodata"
                decoded = None
            elif _match_flag(raw_val, undetect_raw, dtype_kind, itemsize):
                status = "undetect"
                decoded = None
            elif isinstance(raw_val, float) and not isfinite(raw_val):
                status = "nodata"
                decoded = None
            else:
                computed = raw_val * gain + offset
                if not isfinite(computed):
                    status = "nodata"
                    decoded = None
                else:
                    status = "valid"
                    decoded = round(computed, 6)

            sample = {
                "dataset": target_ds_name,
                "data_group": target_data_name,
                "quantity": enc["quantity"],
                "row": row,
                "col": col,
                "raw_code": _json_safe(raw_val),
                "status": status,
                "value": decoded,
                "gain": gain,
                "offset": offset,
                "nodata": _json_safe(nodata_raw),
                "undetect": _json_safe(undetect_raw),
            }
            if object_type in ("PVOL", "SCAN"):
                elangle = target_ds_entry.get("elangle_deg")
                rstart = target_ds_entry.get("rstart")
                rscale = target_ds_entry.get("rscale_m")
                sample["elangle_deg"] = elangle
                if rstart is not None and rscale is not None:
                    rstart_m = rstart if (major, minor) >= (2, 4) else rstart * 1000.0
                    sample["slant_range_m"] = round(rstart_m + (col + 0.5) * rscale, 3)

        return _json_safe(
            {
                "file": str(path),
                "backend": reader.backend_name,
                "conventions": conventions,
                "odim_version": f"{major}.{minor}",
                "object": object_type,
                "what": root_what,
                "where": root_where,
                "dataset_count": len(datasets_meta),
                "datasets": datasets_meta,
                "sample": sample,
            }
        )
