"""Inspect DWD RADOLAN RW one-hour precipitation depth in an ODIM HDF5 grid."""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import floor, isfinite

from geo import checked_point


def utc_text(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def odim_time(date, time):
    if not re.fullmatch(r"[0-9]{8}", str(date)) or not re.fullmatch(r"[0-9]{6}", str(time)):
        raise ValueError("invalid ODIM date or time")
    return datetime.strptime(f"{date}{time}", "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class RWGrid:
    start: datetime
    end: datetime
    source: str
    conventions: str
    rows: int
    columns: int
    xscale: float
    yscale: float
    gain: float
    offset: float
    nodata: int
    undetect: int

    def metadata(self):
        return {
            "source": "Deutscher Wetterdienst (DWD)",
            "odim_source": self.source,
            "conventions": self.conventions,
            "product": "RADOLAN RW",
            "quantity": "accumulated precipitation",
            "units": "mm",
            "accumulation_start_utc": utc_text(self.start),
            "accumulation_end_utc": utc_text(self.end),
            "grid": {"rows": self.rows, "columns": self.columns, "xscale_m": self.xscale, "yscale_m": self.yscale},
        }


@contextmanager
def open_rw(path):
    try:
        from netCDF4 import Dataset
    except ImportError as exc:
        raise ValueError("RADOLAN decoding requires netCDF4; see requirements.txt") from exc

    with Dataset(path, "r") as dataset:
        try:
            what, where = dataset["what"], dataset["where"]
            window, encoding = dataset["dataset1/what"], dataset["dataset1/data1/what"]
            values = dataset["dataset1/data1/data"]
            conventions = dataset.Conventions
            source = what.source
            product, name, quantity = window.product, window.prodname, encoding.quantity
            if quantity != "ACRR":
                raise ValueError("RADOLAN RW requires the ODIM ACRR precipitation quantity")
            start = odim_time(window.startdate, window.starttime)
            end = odim_time(window.enddate, window.endtime)
            nominal = odim_time(what.date, what.time)
            nx, ny = where.xsize, where.ysize
            dx, dy = float(where.xscale), float(where.yscale)
            gain, offset = float(encoding.gain), float(encoding.offset)
            nodata, undetect = float(encoding.nodata), float(encoding.undetect)
            object_type = what.object
        except (AttributeError, KeyError, TypeError) as exc:
            raise ValueError("file lacks required DWD ODIM HDF5 metadata") from exc

        if (
            conventions != "ODIM_H5/V2_3"
            or not isinstance(source, str)
            or "ORG:78" not in source.split(",")
            or (object_type, product, name) != ("COMP", "COMP", "RW")
        ):
            raise ValueError("expected a DWD RADOLAN RW ODIM_H5/V2_3 composite")
        if end - start != timedelta(hours=1) or nominal != end:
            raise ValueError("inconsistent RADOLAN one-hour accumulation times")
        if (
            values.ndim != 2 or values.dtype.kind != "u" or values.dtype.itemsize != 2
            or values.shape != (ny, nx) or min(values.shape) <= 0
            or not all(map(isfinite, (dx, dy, gain, offset, nodata, undetect)))
            or min(dx, dy, gain) <= 0 or nodata == undetect
            or not all(code.is_integer() and 0 <= code <= 65535 for code in (nodata, undetect))
        ):
            raise ValueError("invalid ODIM grid shape, resolution, or packed value metadata")
        values.set_auto_maskandscale(False)
        rows, columns = values.shape
        grid = RWGrid(start, end, source, conventions, rows, columns, dx, dy, gain, offset, int(nodata), int(undetect))
        yield grid, values, where


def validate_rw(path, expected_end):
    with open_rw(path) as (grid, values, where):
        if grid.end != expected_end:
            raise ValueError("RADOLAN accumulation end time differs from the selected DWD object")
        grid_projection(grid, where)
        # Read every cell so a damaged HDF5 payload cannot be published as a validated file.
        values[:]
        return grid.metadata()


def grid_projection(grid, where):
    try:
        from pyproj import CRS, Transformer
        from pyproj.exceptions import ProjError
    except ImportError as exc:
        raise ValueError("RADOLAN geolocation requires pyproj; see requirements.txt") from exc

    try:
        projection = CRS.from_user_input(where.projdef)
        if not projection.is_projected or any(axis.unit_conversion_factor != 1 for axis in projection.axis_info):
            raise ValueError("RADOLAN projection requires meter-based projected axes")
        forward = Transformer.from_crs("EPSG:4326", projection, always_xy=True)
        reverse = Transformer.from_crs(projection, "EPSG:4326", always_xy=True)
        corners = []
        for name in ("UL", "UR", "LL", "LR"):
            latitude, longitude = checked_point(where.getncattr(f"{name}_lat"), where.getncattr(f"{name}_lon"))
            corners.append(forward.transform(longitude, latitude, errcheck=True))
    except (AttributeError, TypeError, ProjError) as exc:
        raise ValueError("cannot read the RADOLAN projection and grid corners") from exc

    (west, north), upper_right, lower_left, lower_right = corners
    east, south = west + grid.columns * grid.xscale, north - grid.rows * grid.yscale
    tolerance = min(grid.xscale, grid.yscale) / 1000
    for actual, expected in zip((upper_right, lower_left, lower_right), ((east, north), (west, south), (east, south))):
        if any(abs(value - reference) > tolerance for value, reference in zip(actual, expected)):
            raise ValueError("RADOLAN grid corners do not match the declared dimensions and resolution")
    return forward, reverse, west, north


def read_rw_cell(path, *, cell=None, point=None):
    if (cell is None) == (point is None):
        raise ValueError("select one cell or geographic point")
    with open_rw(path) as (grid, values, where):
        forward, reverse, west, north = grid_projection(grid, where)
        result = dict(grid.metadata(), file=str(path))
        if point is not None:
            latitude, longitude = checked_point(*point)
            result["requested_point"] = {"latitude": latitude, "longitude": longitude}
            x, y = forward.transform(longitude, latitude)
            if not isfinite(x) or not isfinite(y):
                return dict(result, status="outside_grid", depth_mm=None, raw_code=None, row=None, column=None)
            row, column = floor((north - y) / grid.yscale), floor((x - west) / grid.xscale)
        else:
            row, column = cell
        if not 0 <= row < grid.rows or not 0 <= column < grid.columns:
            if point is not None:
                return dict(result, status="outside_grid", depth_mm=None, raw_code=None, row=None, column=None)
            raise ValueError(f"cell is outside the {grid.rows} by {grid.columns} RADOLAN grid")

        longitude, latitude = reverse.transform(
            west + (column + 0.5) * grid.xscale, north - (row + 0.5) * grid.yscale
        )
        if not isfinite(longitude) or not isfinite(latitude):
            raise ValueError("RADOLAN cell center cannot be geolocated")
        raw = int(values[row, column])
        value = None
        if raw == grid.nodata:
            status = "no_data"
        elif raw == grid.undetect:
            status = "below_detection"
        else:
            value = raw * grid.gain + grid.offset
            if not isfinite(value) or value < 0:
                raise ValueError("decoded RADOLAN precipitation depth is invalid")
            status = "valid"
        return dict(
            result, row=row, column=column, latitude=latitude, longitude=longitude,
            raw_code=raw, status=status, depth_mm=value,
        )
