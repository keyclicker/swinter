"""Get the pinned `fontspector` binary: download once, verify, cache.

Upstream ships `fontspector` as release binaries on GitHub, its
recommended channel; it is not on PyPI, and its crate needs a Rust
toolchain and protobuf to build. So `ensure_fontspector` downloads the
release archive for this machine, checks its SHA-256 against the value
pinned here, and unpacks the one executable into the user's cache:

    <cache>/swinter/fontspector/<version>/<target>/fontspector[.exe]

Later runs use the cached file and need no network. Nothing lands in
the repository.

To move to another version, set `VERSION` and the four hashes from the
release's asset digests (``gh release view fontspector-vX.Y.Z -R
fonttools/fontspector --json assets``), then update the lint baseline.
"""

from __future__ import annotations

import hashlib
import os
import platform
import stat
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

VERSION = "1.9.2"
"""The pinned release. Its binary reports itself as 1.9.1 (upstream)."""

RELEASES = "https://github.com/fonttools/fontspector/releases/download"

TIMEOUT_S = 60
"""Seconds without data before a download gives up."""


@dataclass(frozen=True)
class Asset:
    """One release archive.

    Attributes:
        target: Rust target triple, part of the archive's name.
        sha256: The archive's pinned digest.
        suffix: ``.tar.gz`` or ``.zip``.
    """

    target: str
    sha256: str
    suffix: str

    @property
    def name(self) -> str:
        """The archive's file name."""

        return f"fontspector-{VERSION}-{self.target}{self.suffix}"

    @property
    def url(self) -> str:
        """Where the release serves it."""

        return f"{RELEASES}/fontspector-v{VERSION}/{self.name}"

    @property
    def exe(self) -> str:
        """The executable's name inside the archive."""

        return "fontspector.exe" if "windows" in self.target \
            else "fontspector"


ASSETS: dict[tuple[str, str], Asset] = {
    ("linux", "x86_64"): Asset(
        "x86_64-unknown-linux-gnu",
        "05fbc47191172339b6c8538d81b33c97581ed240586d46a13f640edac5eb4e8d",
        ".tar.gz",
    ),
    ("darwin", "x86_64"): Asset(
        "x86_64-apple-darwin",
        "f4c88761e271b4dc6da23a9c0407d3da6c2312cf6464f97442cf976509eb41fb",
        ".tar.gz",
    ),
    ("darwin", "arm64"): Asset(
        "aarch64-apple-darwin",
        "6c7bc72f99cb7f082f4a0ae12200faa254e306dc707d64bce2b6495e61117e8d",
        ".tar.gz",
    ),
    ("win32", "amd64"): Asset(
        "x86_64-pc-windows-gnu",
        "d43dea5acf908c1947d6bfdb071940400abf6bbd5ad9bf21733f260ad108a715",
        ".zip",
    ),
}
"""Release archives by ``(sys.platform, machine)``, machine lowercased."""


class FontspectorError(RuntimeError):
    """`fontspector` cannot be had: no build for this machine, offline,
    or a download that does not match its pinned digest."""


# ---------------------------------------------------------------------------
# Where


def this_asset() -> Asset:
    """Return the release archive for this machine.

    Raises:
        FontspectorError: Upstream ships no binary for it.
    """

    key = (sys.platform, platform.machine().lower())
    if key not in ASSETS:
        raise FontspectorError(
            f"fontspector {VERSION} has no release binary for "
            f"{key[0]} {key[1]}; build it (`cargo install fontspector "
            f"--version {VERSION}`) and pass --fontspector PATH"
        )
    return ASSETS[key]


def user_cache() -> Path:
    """Return the per-user cache folder of this OS.

    `%LOCALAPPDATA%` on Windows, `~/Library/Caches` on macOS,
    `$XDG_CACHE_HOME` or `~/.cache` elsewhere.
    """

    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"])
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches"
    xdg = os.environ.get("XDG_CACHE_HOME")
    return Path(xdg) if xdg else Path.home() / ".cache"


def cached_path(asset: Asset, cache: Path | None = None) -> Path:
    """Return where the executable of ``asset`` lives once unpacked."""

    base = cache or user_cache()
    return base / "swinter" / "fontspector" / VERSION / asset.target \
        / asset.exe


# ---------------------------------------------------------------------------
# Get


def ensure_fontspector(cache: Path | None = None) -> Path:
    """Return the pinned executable, downloading it on first use.

    Args:
        cache: The cache folder; default `user_cache`.

    Raises:
        FontspectorError: No binary for this machine, the download
            failed, or its digest is not the pinned one.
    """

    asset = this_asset()
    exe = cached_path(asset, cache)
    if exe.is_file():
        return exe

    exe.parent.mkdir(parents=True, exist_ok=True)
    print(f"fontspector {VERSION}: downloading {asset.url}", file=sys.stderr)
    with tempfile.TemporaryDirectory(dir=exe.parent) as tmp:
        archive = Path(tmp, asset.name)
        download(asset.url, archive)
        verify(archive, asset.sha256)
        unpacked = unpack(archive, asset.exe, Path(tmp))
        unpacked.chmod(unpacked.stat().st_mode | stat.S_IXUSR
                       | stat.S_IXGRP | stat.S_IXOTH)
        os.replace(unpacked, exe)
    return exe


def download(url: str, out: Path) -> None:
    """Fetch ``url`` into ``out``.

    Raises:
        FontspectorError: No network, or the server refused.
    """

    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as response, \
                out.open("wb") as f:
            while chunk := response.read(1 << 20):
                f.write(chunk)
    except (urllib.error.URLError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise FontspectorError(
            f"cannot download fontspector {VERSION} ({reason}). It is "
            f"downloaded once, then cached: connect and run again, or "
            f"pass --fontspector PATH"
        ) from e


def verify(archive: Path, sha256: str) -> None:
    """Check the archive's SHA-256 against the pinned one.

    Raises:
        FontspectorError: It differs.
    """

    digest = hashlib.sha256()
    with archive.open("rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    if digest.hexdigest() != sha256:
        raise FontspectorError(
            f"{archive.name}: SHA-256 {digest.hexdigest()}, pinned "
            f"{sha256}; not using it"
        )


def unpack(archive: Path, exe: str, into: Path) -> Path:
    """Extract the one member named ``exe`` (in any folder) and nothing
    else; return its path.

    Raises:
        FontspectorError: The archive holds no such file.
    """

    out = into / exe
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            member = next((m for m in z.infolist()
                           if Path(m.filename).name == exe
                           and not m.is_dir()), None)
            if member is not None:
                out.write_bytes(z.read(member))
                return out
    else:
        with tarfile.open(archive, "r:gz") as t:
            member = next((m for m in t.getmembers()
                           if Path(m.name).name == exe and m.isfile()),
                          None)
            source = t.extractfile(member) if member else None
            if source is not None:
                out.write_bytes(source.read())
                return out
    raise FontspectorError(f"{archive.name} holds no {exe}")
