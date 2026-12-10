"""Resolve and download exact DWD RADOLAN RW objects from Open Data."""

import hashlib
import os
import re
import tarfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from http_data import ResourceNotFound, get_bytes
from radolan import validate_rw


DIRECTORY = "https://opendata.dwd.de/weather/radar/radolan/rw/"
ARCHIVE_DIRECTORY = "https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/radolan/recent/hdf5/"
OBJECT_NAME = "raa01-rw_10000-{stamp}-dwd---bin.hdf5"
INDEX_LINK = re.compile(r'href="raa01-rw_10000-([0-9]{10})-dwd---bin\.hdf5"')
UTC_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::00)?(?:Z|\+00:00)")
HDF5_MAGIC = b"\x89HDF\r\n\x1a\n"
MAX_GRID_BYTES = 20_000_000
MAX_ARCHIVE_BYTES = 100_000_000


def resolve_object(at):
    if at is not None:
        if not UTC_TIME.fullmatch(at):
            raise ValueError("--at expects an exact UTC time, such as 2026-12-08T09:30Z")
        end = datetime.fromisoformat(at)
        if not 2000 <= end.year <= 2099:
            raise ValueError("DWD short object timestamps support years from 2000 through 2099")
        return OBJECT_NAME.format(stamp=f"{end:%y%m%d%H%M}"), end

    index = get_bytes(DIRECTORY, max_bytes=2_000_000, accept="text/html")
    try:
        timestamps = INDEX_LINK.findall(index.decode("utf-8"))
        stamp = max(timestamps, default=None)
        if stamp is None:
            raise ValueError("DWD directory contains no timestamped RADOLAN RW HDF5 objects")
        end = datetime.strptime("20" + stamp, "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"cannot resolve a RADOLAN RW object from the DWD index: {exc}") from exc
    return OBJECT_NAME.format(stamp=stamp), end


def archive_grid(url, filename):
    payload = get_bytes(url, max_bytes=MAX_ARCHIVE_BYTES, accept="application/gzip, application/octet-stream")
    try:
        archive = tarfile.open(fileobj=BytesIO(payload), mode="r:gz")
        with archive:
            for member in archive:
                if member.name != filename:
                    continue
                if not member.isfile() or member.size > MAX_GRID_BYTES:
                    raise ValueError(f"invalid HDF5 member in DWD daily archive: {filename}")
                # Open just the exact named member in memory. Do not extract archive paths.
                with archive.extractfile(member) as grid:
                    return grid.read()
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise ValueError("DWD daily archive could not be read") from exc
    raise ResourceNotFound(f"DWD daily archive has no exact member {filename}")


def fetch_rw(output, *, at=None):
    output = Path(output)
    if os.path.lexists(output):
        raise FileExistsError(f"output already exists: {output}")
    if not output.parent.is_dir():
        raise OSError(f"output directory does not exist: {output.parent}")

    filename, expected_end = resolve_object(at)
    url = DIRECTORY + filename
    archive_member = None
    try:
        payload = get_bytes(url, max_bytes=MAX_GRID_BYTES, accept="application/octet-stream")
    except ResourceNotFound as exc:
        if at is None:
            raise OSError("the selected DWD object disappeared from the rolling feed; rerun the lookup") from exc
        url = f"{ARCHIVE_DIRECTORY}RW-hdf5-{expected_end:%y%m%d}.tar.gz"
        try:
            payload = archive_grid(url, filename)
        except ResourceNotFound as absent:
            raise OSError(
                f"exact DWD RW grid is absent from the operational feed and recent archive: {expected_end.isoformat()}"
            ) from absent
        archive_member = filename
    if not payload.startswith(HDF5_MAGIC):
        raise ValueError("DWD response is not an HDF5 file")

    staging_path = None
    try:
        with NamedTemporaryFile(dir=output.parent, prefix=".radolan-", suffix=".hdf5", delete=False) as staging:
            staging_path = Path(staging.name)
            staging.write(payload)
        metadata = validate_rw(staging_path, expected_end)
        # Publish an already validated file without overwriting an existing destination on retry.
        os.link(staging_path, output)
    finally:
        if staging_path is not None:
            staging_path.unlink(missing_ok=True)
    return dict(
        metadata,
        source_url=url,
        requested_end_utc=at,
        object_name=filename,
        archive_member=archive_member,
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        file=str(output),
        bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
    )
