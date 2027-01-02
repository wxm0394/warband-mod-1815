#!/usr/bin/env python3
"""Deterministic asset bundler for warband-mod-1815.

Scans a source asset directory, splits files into deterministic tar archives
(compressed with zstd if available, otherwise gzip), and writes assets.lock.json.
Uses Python 3.8+ standard library only.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

MIB = 1024 * 1024
HASH_CHUNK_SIZE = 1024 * 1024
DEFAULT_REPO_RELEASES_BASE = (
    "https://github.com/wxm0394/warband-mod-1815/releases/download"
)


class PackError(Exception):
    """Raised on expected packaging or validation errors."""


@dataclass(frozen=True)
class FileEntry:
    rel_path: str
    abs_path: Path
    size: int
    sha256: str


@dataclass(frozen=True)
class VolumeSpec:
    name: str
    files: List[FileEntry]

    @property
    def raw_size(self) -> int:
        return sum(item.size for item in self.files)


def sha256_file(path: Path) -> Tuple[str, int]:
    """Return (hex_sha256, byte_size) for a file by streaming in chunks."""
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
            total += len(chunk)
    return digest.hexdigest(), total


def scan_source_files(src_dir: Path) -> List[FileEntry]:
    """Recursively scan src_dir and return FileEntry list sorted by POSIX rel_path."""
    if not src_dir.exists():
        raise PackError(f"Source directory does not exist: {src_dir}")
    if not src_dir.is_dir():
        raise PackError(f"Source path is not a directory: {src_dir}")

    collected: List[Tuple[str, Path]] = []
    for root, dirs, filenames in os.walk(src_dir):
        dirs.sort()
        filenames.sort()
        root_path = Path(root)
        for filename in filenames:
            abs_path = root_path / filename
            if not abs_path.is_file():
                continue
            rel_path = abs_path.relative_to(src_dir).as_posix()
            collected.append((rel_path, abs_path))

    collected.sort(key=lambda item: item[0])

    entries: List[FileEntry] = []
    for rel_path, abs_path in collected:
        digest, size = sha256_file(abs_path)
        entries.append(
            FileEntry(
                rel_path=rel_path,
                abs_path=abs_path,
                size=size,
                sha256=digest,
            )
        )
    return entries


def partition_volumes(entries: Sequence[FileEntry], max_bytes: int) -> List[VolumeSpec]:
    """Split sorted entries into core and greedy textures-NN volumes."""
    core_files: List[FileEntry] = []
    texture_files: List[FileEntry] = []

    for entry in entries:
        if entry.rel_path.startswith("Textures/"):
            texture_files.append(entry)
        elif entry.rel_path.startswith("Resource/") or entry.rel_path.startswith("Music/"):
            core_files.append(entry)
        else:
            print(
                f"Warning: '{entry.rel_path}' is outside Resource/, Music/, and Textures/; "
                "assigning to 'core' volume.",
                file=sys.stderr,
            )
            core_files.append(entry)

    volumes: List[VolumeSpec] = []
    if core_files:
        volumes.append(VolumeSpec(name="core", files=core_files))

    texture_batches: List[List[FileEntry]] = []
    current_batch: List[FileEntry] = []
    current_size = 0

    for entry in texture_files:
        if entry.size > max_bytes:
            if current_batch:
                texture_batches.append(current_batch)
                current_batch = []
                current_size = 0
            texture_batches.append([entry])
        elif current_batch and (current_size + entry.size > max_bytes):
            texture_batches.append(current_batch)
            current_batch = [entry]
            current_size = entry.size
        else:
            current_batch.append(entry)
            current_size += entry.size

    if current_batch:
        texture_batches.append(current_batch)

    for idx, batch in enumerate(texture_batches, start=1):
        volumes.append(VolumeSpec(name=f"textures-{idx:02d}", files=batch))

    return volumes


def _write_deterministic_tar_members(tf: tarfile.TarFile, files: Sequence[FileEntry]) -> None:
    """Write files into an open TarFile with normalized metadata in path-sorted order."""
    for entry in sorted(files, key=lambda item: item.rel_path):
        info = tarfile.TarInfo(name=entry.rel_path)
        info.size = entry.size
        info.mtime = 0
        info.uid = 0
        info.gid = 0
        info.uname = ""
        info.gname = ""
        info.mode = 0o644
        info.type = tarfile.REGTYPE
        with entry.abs_path.open("rb") as src_fh:
            tf.addfile(info, src_fh)


def write_volume_archive(
    volume: VolumeSpec,
    out_dir: Path,
    version: str,
    zstd_bin: Optional[str],
) -> Path:
    """Create a deterministic compressed tar archive for volume and return its path."""
    if zstd_bin is not None:
        archive_name = f"assets-{volume.name}-v{version}.tar.zst"
        archive_path = out_dir / archive_name
        cmd = [zstd_bin, "-3", "-T0", "-q", "-f", "-o", str(archive_path)]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert proc.stdin is not None
        assert proc.stderr is not None
        write_error: Optional[BaseException] = None
        try:
            with tarfile.open(
                fileobj=proc.stdin,
                mode="w|",
                format=tarfile.GNU_FORMAT,
            ) as tf:
                _write_deterministic_tar_members(tf, volume.files)
        except BaseException as exc:
            write_error = exc
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

        stderr_bytes = proc.stderr.read()
        proc.stderr.close()
        returncode = proc.wait()

        if write_error is not None or returncode != 0:
            if archive_path.exists():
                try:
                    archive_path.unlink()
                except OSError:
                    pass
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()
            if write_error is not None:
                detail = f"{write_error}"
                if stderr_text:
                    detail = f"{detail} (zstd stderr: {stderr_text})"
                raise PackError(f"Failed to write tar stream for '{volume.name}': {detail}")
            raise PackError(
                f"zstd exited with status {returncode} for '{volume.name}': {stderr_text}"
            )
        return archive_path

    archive_name = f"assets-{volume.name}-v{version}.tar.gz"
    archive_path = out_dir / archive_name
    try:
        with archive_path.open("wb") as raw_fh:
            with gzip.GzipFile(
                filename="",
                mode="wb",
                fileobj=raw_fh,
                mtime=0,
            ) as gz_fh:
                with tarfile.open(
                    fileobj=gz_fh,
                    mode="w",
                    format=tarfile.GNU_FORMAT,
                ) as tf:
                    _write_deterministic_tar_members(tf, volume.files)
    except BaseException:
        if archive_path.exists():
            try:
                archive_path.unlink()
            except OSError:
                pass
        raise
    return archive_path


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pack mod assets into deterministic versioned tar archives and generate assets.lock.json."
    )
    parser.add_argument(
        "--src",
        default=".assets-src",
        help="Source assets directory (default: .assets-src)",
    )
    parser.add_argument(
        "--out",
        default="dist",
        help="Output directory for archives (default: dist)",
    )
    parser.add_argument(
        "--lock",
        default="assets.lock.json",
        help="Output lockfile path (default: assets.lock.json)",
    )
    parser.add_argument(
        "--version",
        default="0.1.0",
        help="Asset bundle version (default: 0.1.0)",
    )
    parser.add_argument(
        "--max-mib",
        type=float,
        default=300.0,
        help="Maximum uncompressed MiB per Textures volume (default: 300)",
    )
    parser.add_argument(
        "--append-volume",
        default=None,
        help=(
            "Pack all files in --src into a single named volume (e.g. 'phase5-nw') "
            "and idempotently upsert that archive entry into an existing --lock file."
        ),
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)

    if args.max_mib <= 0:
        raise PackError(f"--max-mib must be greater than 0, got {args.max_mib}")
    if not args.version or "/" in args.version or "\\" in args.version:
        raise PackError(f"Invalid --version value: {args.version!r}")

    src_dir = Path(args.src)
    out_dir = Path(args.out)
    lock_path = Path(args.lock)
    max_bytes = int(args.max_mib * MIB)
    if max_bytes <= 0:
        raise PackError(f"--max-mib is too small: {args.max_mib}")

    entries = scan_source_files(src_dir)
    if not entries:
        raise PackError(f"No files found under source directory: {src_dir}")

    if args.append_volume:
        vol_name = args.append_volume.strip()
        if not vol_name or "/" in vol_name or "\\" in vol_name:
            raise PackError(f"Invalid --append-volume value: {args.append_volume!r}")
        volumes = [VolumeSpec(name=vol_name, files=list(entries))]
    else:
        volumes = partition_volumes(entries, max_bytes=max_bytes)
    out_dir.mkdir(parents=True, exist_ok=True)

    zstd_bin = shutil.which("zstd")
    if zstd_bin is None:
        print("Note: 'zstd' not found in PATH; falling back to deterministic .tar.gz.", file=sys.stderr)

    archives_meta: List[Dict[str, object]] = []
    for volume in volumes:
        archive_path = write_volume_archive(
            volume=volume,
            out_dir=out_dir,
            version=args.version,
            zstd_bin=zstd_bin,
        )
        archive_sha256, archive_size = sha256_file(archive_path)
        archives_meta.append(
            {
                "name": archive_path.name,
                "sha256": archive_sha256,
                "size": archive_size,
                "files": [
                    {
                        "path": item.rel_path,
                        "sha256": item.sha256,
                        "size": item.size,
                    }
                    for item in volume.files
                ],
            }
        )
        raw_mib = volume.raw_size / MIB
        archive_mib = archive_size / MIB
        print(
            f"[{volume.name}] files={len(volume.files)} "
            f"raw={raw_mib:.2f} MiB archive={archive_mib:.2f} MiB "
            f"sha256={archive_sha256[:12]}"
        )

    release_tag = f"assets-v{args.version}"
    if args.append_volume and lock_path.is_file():
        existing = json.loads(lock_path.read_text(encoding="utf-8"))
        new_names = {item["name"] for item in archives_meta}
        new_paths = {
            f["path"]
            for item in archives_meta
            for f in item["files"]  # type: ignore[index]
        }
        merged_archives: List[Dict[str, object]] = []
        for old_arch in existing.get("archives", []):
            if old_arch.get("name") in new_names:
                continue
            for old_f in old_arch.get("files", []):
                if old_f.get("path") in new_paths:
                    raise PackError(
                        f"Duplicate file path '{old_f.get('path')}' already exists in archive '{old_arch.get('name')}'"
                    )
            merged_archives.append(old_arch)
        merged_archives.extend(archives_meta)
        lock_payload = {
            "version": existing.get("version", args.version),
            "release_tag": existing.get("release_tag", release_tag),
            "base_url": existing.get("base_url", f"{DEFAULT_REPO_RELEASES_BASE}/{release_tag}/"),
            "archives": merged_archives,
        }
    else:
        lock_payload = {
            "version": args.version,
            "release_tag": release_tag,
            "base_url": f"{DEFAULT_REPO_RELEASES_BASE}/{release_tag}/",
            "archives": archives_meta,
        }

    if lock_path.parent != Path("."):
        lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(
        json.dumps(lock_payload, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote lockfile: {lock_path} ({len(archives_meta)} archive(s))")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PackError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except OSError as exc:
        print(f"I/O error: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("Error: Interrupted by user.", file=sys.stderr)
        sys.exit(130)
