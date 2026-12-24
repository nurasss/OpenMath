"""Offline build from one staged source snapshot."""

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from hashlib import sha1, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from packages import package

ROOT = Path(__file__).resolve().parent
ZIP, SPDX, INFO = "OpenMath.zip", "OpenMath.spdx.json", "provenance.json"
SUM = "SHA256SUMS"
PATTERNS = (
    "*.py",
    "tools/*.py",
    "*.md",
    "*.cjs",
    "web/*.js",
    "web/*.css",
    "web/*.html",
    "qa/*.json",
    "qa/*.ocad",
    "qa/*.dxf",
    "qa/S02.zip",
    "qa/legacy-bad.zip",
    "qa/*.csv",
)
FIXTURES = """
import app, csv, json, sqlite3, tempfile
from pathlib import Path
from service import ROUTES, dispatch
with tempfile.TemporaryDirectory() as folder:
    state = app.Store(folder).restore(Path('qa/S02.zip').read_bytes(), app.validate_import)
    assert [r['results'][2]['value'] for r in state['runs']] == [6000, 7500]
for kind in ROUTES:
    packet = json.loads(Path('qa', kind+'.json').read_bytes())
    assert packet['kind'] == kind
    assert dispatch(sqlite3.connect(':memory:'), 'POST', '/v1/transfers', {}, packet)[0] == 201
rows = list(csv.reader(Path('qa/series.csv').read_text().splitlines(), delimiter=';'))
assert [r[1] for r in rows[1:]] == ['0','120','NA','0','150']
"""


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf8")


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def build(tmp, key, quality=False, compare=False):
    stage = tmp / "src"
    sources = {}
    for pattern in PATTERNS:
        for src in sorted(ROOT.glob(pattern)):
            if src.is_symlink() or src.resolve() != src:
                raise ValueError(src.name)
            name = src.relative_to(ROOT).as_posix()
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(src.read_bytes())
            sources[name] = checksum(path)
    checks = []

    def run(label, *cmd):
        subprocess.run(cmd, cwd=stage, check=True)
        checks.append(label)

    if quality:
        files = sorted(n for n in sources if n.endswith(".py"))
        run("format", "ruff", "format", "--isolated", "--check", *files)
        run("lint", "ruff", "check", "--isolated", "--select", "E4,E7,E9,F,I", *files)
        run("types", "mypy", "--check-untyped-defs", "--python-version", "3.12", *files)
    run("compile", sys.executable, "-m", "compileall", "-q", ".")
    for name in sources:
        if name.endswith((".js", ".cjs")):
            run(name, "node", "--check", name)
    run("unittest", sys.executable, "-m", "unittest", "-v")
    run("fixtures", sys.executable, "-c", FIXTURES)
    with ZipFile(tmp / ZIP, "w") as archive:
        for name, sha in sorted(sources.items()):
            data = (stage / name).read_bytes()
            if sha256(data).hexdigest() != sha:
                raise ValueError(name)
            archive.writestr(ZipInfo(name), data)
    with ZipFile(tmp / ZIP) as archive:
        if archive.testzip():
            raise ValueError(ZIP)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    try:
        commit = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain", "--", ".", ":(exclude)" + tmp.name))
        now = git("show", "-s", "--format=%ct", "HEAD")
        now = datetime.fromtimestamp(int(now), timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        commit, dirty, now = (
            "unknown",
            True,
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    if key and dirty:
        raise ValueError("Signing requires clean checkout")
    version = checksum(tmp / ZIP)
    packages = []
    links = []
    for ident, name, rev in [
        ("Source", "OpenMath", version),
        ("Runtime", "Python", "3.11+"),
        ("LinuxFilter", "libseccomp", "ABI 2 (Linux)"),
    ]:
        packages.append(
            dict(
                SPDXID="SPDXRef-" + ident,
                name=name,
                versionInfo=rev,
                downloadLocation="NOASSERTION",
                filesAnalyzed=False,
                licenseDeclared="NOASSERTION",
                licenseConcluded="NOASSERTION",
                copyrightText="NOASSERTION",
            )
        )
    packages[0]["checksums"] = [dict(algorithm="SHA256", checksumValue=version)]
    for a, relation, b in [
        ("DOCUMENT", "DESCRIBES", "Source"),
        ("Source", "DEPENDS_ON", "Runtime"),
        ("Source", "DEPENDS_ON", "LinuxFilter"),
    ]:
        links.append(
            dict(
                spdxElementId="SPDXRef-" + a,
                relationshipType=relation,
                relatedSpdxElement="SPDXRef-" + b,
            )
        )
    records = []
    fingerprints = []
    for index, (filename, hash256) in enumerate(sorted(sources.items())):
        fingerprint = sha1(
            (stage / filename).read_bytes(), usedforsecurity=False
        ).hexdigest()
        fingerprints.append(fingerprint)
        file_id = f"SPDXRef-File-{index}"
        records.append(
            dict(
                fileName="./" + filename,
                SPDXID=file_id,
                checksums=[
                    dict(algorithm="SHA1", checksumValue=fingerprint),
                    dict(algorithm="SHA256", checksumValue=hash256),
                ],
                licenseConcluded="NOASSERTION",
                licenseInfoInFiles=["NOASSERTION"],
                copyrightText="NOASSERTION",
            )
        )
        links.append(
            dict(
                spdxElementId="SPDXRef-Source",
                relationshipType="CONTAINS",
                relatedSpdxElement=file_id,
            )
        )
    packages[0].update(
        filesAnalyzed=True,
        licenseInfoFromFiles=["NOASSERTION"],
        versionInfo="1.1.0-rc1",
        packageVerificationCode=dict(
            packageVerificationCodeValue=sha1(
                "".join(sorted(fingerprints)).encode(), usedforsecurity=False
            ).hexdigest()
        ),
    )
    dump(
        tmp / SPDX,
        dict(
            spdxVersion="SPDX-2.3",
            dataLicense="CC0-1.0",
            SPDXID="SPDXRef-DOCUMENT",
            name="OpenMath",
            documentNamespace="https://example.invalid/openmath/" + version + "/" + now,
            creationInfo=dict(created=now, creators=["Tool: OpenMath-build"]),
            packages=packages,
            files=records,
            relationships=links,
        ),
    )
    targets = package(stage, tmp)
    dump(
        tmp / INFO,
        dict(
            created=now,
            gitSHA=commit,
            dirty=dirty,
            productVersion="1.1.0-rc1",
            node=subprocess.check_output(["node", "-v"], text=True).strip(),
            packages={n: checksum(tmp / n) for n in targets},
            sourceSHA256=version,
            files=sources,
            platform=platform.system(),
            machine=platform.machine(),
            python=platform.python_version(),
            passed=checks,
            signed=bool(key) or (compare and (ROOT / (SUM + ".sig")).is_file()),
        ),
    )
    outputs = [ZIP, SPDX, INFO, *targets]
    (tmp / SUM).write_bytes(
        "".join(f"{checksum(tmp / n)}  {n}\n" for n in outputs).encode()
    )
    outputs.append(SUM)
    if compare:
        for name in outputs:
            if checksum(tmp / name) != checksum(ROOT / name):
                raise ValueError("Rebuild mismatch: " + name)
        return
    if key:
        subprocess.run(
            [
                "openssl",
                "dgst",
                "-sha256",
                "-sign",
                key.resolve(),
                "-out",
                tmp / (SUM + ".sig"),
                tmp / SUM,
            ],
            check=True,
        )
        outputs.append(SUM + ".sig")
    (ROOT / (SUM + ".sig")).unlink(missing_ok=True)
    for name in outputs:
        (tmp / name).replace(ROOT / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", action="store_true")
    parser.add_argument("--sign-key", type=Path)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(dir=ROOT) as folder:
        build(Path(folder), args.sign_key, args.quality, args.compare)
