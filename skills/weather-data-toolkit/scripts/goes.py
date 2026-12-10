"""Read one native fixed-grid GOES ABI L2 Cloud and Moisture Imagery pixel."""

import math


def read_goes_pixel(path, row, column):
    try:
        from netCDF4 import Dataset
        from numpy import atleast_1d
        from numpy.ma import is_masked
        from pyproj import CRS, Transformer
        from pyproj.exceptions import CRSError, ProjError
    except ImportError as exc:
        raise ValueError("GOES inspection requires netCDF4 and pyproj; see requirements.txt") from exc

    with Dataset(path, "r") as dataset:
        variables = dataset.variables
        try:
            image, flags, x, y, band = (variables[name] for name in ("CMI", "DQF", "x", "y", "band_id"))
            projection = variables[image.grid_mapping]
            mapping = {name: projection.getncattr(name) for name in projection.ncattrs()}
            height, major, minor, origin_latitude, origin_longitude = (
                float(mapping[name])
                for name in (
                    "perspective_point_height",
                    "semi_major_axis",
                    "semi_minor_axis",
                    "latitude_of_projection_origin",
                    "longitude_of_projection_origin",
                )
            )
            standard_name = image.standard_name
            units = image.units
            platform = dataset.platform_ID
            flag_codes = atleast_1d(flags.flag_values)
            flag_meanings = flags.flag_meanings.split()
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise ValueError("file lacks required GOES ABI L2 CMI metadata") from exc
        if (
            not str(platform).startswith("G")
            or not str(platform)[1:].isdigit()
            or image.dimensions != ("y", "x")
            or flags.dimensions != image.dimensions
            or flags.shape != image.shape
            or x.dimensions != ("x",)
            or y.dimensions != ("y",)
            or getattr(x, "units", None) != "rad"
            or getattr(y, "units", None) != "rad"
            or mapping.get("grid_mapping_name") != "geostationary"
            or mapping.get("sweep_angle_axis") != "x"
            or not all(map(math.isfinite, (height, major, minor, origin_latitude, origin_longitude)))
            or height <= 0
            or not 0 < minor <= major
            or origin_latitude != 0
            or not -180 <= origin_longitude <= 180
            or flag_codes.ndim != 1
            or len(flag_codes) != len(flag_meanings)
        ):
            raise ValueError("file is not a supported native fixed-grid GOES ABI L2 CMI product")
        if not 0 <= row < image.shape[0]:
            raise ValueError(f"row must be between 0 and {image.shape[0] - 1}")
        if not 0 <= column < image.shape[1]:
            raise ValueError(f"column must be between 0 and {image.shape[1] - 1}")

        band_number = band[:]
        if band_number.size != 1 or is_masked(band_number):
            raise ValueError("GOES CMI product must contain a single ABI band")

        scan_x, scan_y = x[column], y[row]
        if is_masked(scan_x) or is_masked(scan_y) or not all(map(math.isfinite, (scan_x, scan_y))):
            raise ValueError("GOES fixed-grid scan angles are missing or invalid")
        try:
            native = CRS.from_cf(mapping)
            transform = Transformer.from_crs(native, native.geodetic_crs, always_xy=True)
            longitude, latitude = transform.transform(float(scan_x) * height, float(scan_y) * height)
        except (CRSError, ProjError) as exc:
            raise ValueError("unable to interpret the GOES fixed-grid projection") from exc

        value, flag = image[row, column], flags[row, column]
        code = None if is_masked(flag) else int(flag)
        flag_labels = {int(number): name for number, name in zip(flag_codes, flag_meanings, strict=True)}
        meaning = flag_labels.get(code)
        if not math.isfinite(longitude) or not math.isfinite(latitude):
            latitude = longitude = None
            status = "off_earth"
        elif meaning not in {"good_pixel_qf", "conditionally_usable_pixel_qf", None}:
            status = "invalid_quality"
        elif is_masked(value) or not math.isfinite(value):
            status = "missing_value"
        elif meaning == "good_pixel_qf":
            status = "valid"
        elif meaning == "conditionally_usable_pixel_qf":
            status = "conditionally_usable"
        else:
            status = "unknown_quality"

        return {
            "source": "NOAA GOES ABI L2 Cloud and Moisture Imagery",
            "file": str(path),
            "dataset_name": getattr(dataset, "dataset_name", None),
            "platform": platform,
            "band": int(band_number.item()),
            "scene": getattr(dataset, "scene_id", None),
            "scan_start_utc": getattr(dataset, "time_coverage_start", None),
            "scan_end_utc": getattr(dataset, "time_coverage_end", None),
            "row": row,
            "column": column,
            "latitude": latitude,
            "longitude": longitude,
            "quantity": standard_name,
            "units": units,
            "quality_code": code,
            "quality_meaning": meaning,
            "status": status,
            "value": float(value) if status in {"valid", "conditionally_usable"} else None,
        }
