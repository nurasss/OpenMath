"""Deterministic offline packages. No credentials or live project data."""

import gzip
import io
import tarfile
from pathlib import PurePosixPath
from zipfile import ZipFile, ZipInfo

FILES = (
    "admin app engine exchange formats isolated links ops service storage sync team workflow"
).split()
DEB = "openmath_1.1.0~rc1_all.deb"
CONTROL = b"""Package: openmath
Version: 1.1.0~rc1
Architecture: all
Maintainer: OpenMath
Depends: python3 (>= 3.11), libseccomp2
Section: science
Priority: optional
Description: OpenMath local engineering worksheets (internal verification)
"""
DESKTOP = b"""[Desktop Entry]
Version=1.0
Name=OpenMath
Type=Application
Exec=/usr/bin/openmath --open
Terminal=true
Categories=Education;Science;Math;
"""
SHELL = b"""#!/bin/sh
exec /usr/bin/python3 -BEs /usr/lib/openmath/app.py "$@"
"""


def tar(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as out:
        for folder in sorted(
            {
                str(p)
                for name in entries
                for p in PurePosixPath(name).parents
                if str(p) != "."
            }
        ):
            directory = tarfile.TarInfo("./" + folder + "/")
            directory.type, directory.mode = tarfile.DIRTYPE, 0o755
            out.addfile(directory)
        for name, (data, mode) in sorted(entries.items()):
            item = tarfile.TarInfo("./" + name)
            item.size, item.mode = len(data), mode
            out.addfile(item, io.BytesIO(data))
    return gzip.compress(stream.getvalue(), mtime=0)


def deb(path, files):
    contents = {
        "usr/lib/openmath/" + name: (data, 0o644) for name, data in files.items()
    }
    contents["usr/bin/openmath"] = SHELL, 0o755
    contents["usr/share/applications/openmath.desktop"] = DESKTOP, 0o644
    with path.open("wb") as archive:
        archive.write(b"!<arch>\n")
        for name, data in [
            ("debian-binary", b"2.0\n"),
            ("control.tar.gz", tar({"control": (CONTROL, 0o644)})),
            ("data.tar.gz", tar(contents)),
        ]:
            archive.write(
                f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode()
            )
            archive.write(data)
            if len(data) % 2:
                archive.write(b"\n")


def package(stage, tmp):
    paths = (
        [stage / (name + ".py") for name in FILES]
        + list((stage / "web").glob("*"))
        + [stage / "README.md", stage / "V1.1.md"]
    )
    files = {p.relative_to(stage).as_posix(): p.read_bytes() for p in paths}
    deb(tmp / DEB, files)
    outputs = [DEB]
    for target, launcher, cmd in (
        (
            "windows-x64",
            "OpenMath.cmd",
            b'@echo off\r\ncd /d "%~dp0"\r\npy -3 -BEs app.py --open\r\nif errorlevel 1 pause\r\n',
        ),
        (
            "macos-arm64",
            "OpenMath.command",
            b'#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec python3 -BEs app.py --open\n',
        ),
    ):
        name = f"OpenMath-{target}-portable.zip"
        with ZipFile(tmp / name, "w") as out:
            for filename, data in sorted({**files, launcher: cmd}.items()):
                item = ZipInfo("OpenMath/" + filename)
                item.create_system = 3
                item.external_attr = (
                    0o100755 if filename == launcher else 0o100644
                ) << 16
                out.writestr(item, data)
        with ZipFile(tmp / name) as archive:
            if archive.testzip() or archive.read("OpenMath/app.py") != files["app.py"]:
                raise ValueError(name)
        outputs.append(name)
    return outputs
