"""Local candidate gate. Never publishes or issues signatures."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTTP_SHA = "64dc95714874b5bc0f209118d23de628e16ec760965dcc26b1adac284c6a0948"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--profile", choices=("dev", "release"), required=True)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument(
        "--kit",
        type=Path,
        default=Path(os.getenv("OPENMATH_KIT", ROOT.parent / "OpenMath-v1.1.0-Agent")),
    )
    args = cli.parse_args()
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    os.chdir(ROOT)
    missing = []
    failed = []

    def git(*cmd):
        return subprocess.check_output(["git", *cmd], text=True).strip()

    sha = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain"))

    def run(name, *command):
        target = out / name
        with target.open("wb") as stream:
            outcome = subprocess.run(command, stdout=stream, stderr=stream)
        if outcome.returncode:
            failed.append(name)
            return False
        return True

    run("reference.json", sys.executable, "tools/reference.py")
    checker = args.kit / "check_openmath.py"
    if not checker.is_file():
        missing.append("check_openmath.py")
    elif digest(checker) != HTTP_SHA:
        failed.append("HTTP checksum")
    elif run("http.json", sys.executable, checker, ROOT):
        data = json.loads((out / "http.json").read_bytes())
        if (
            data["commit"] != sha
            or data["total"] != 22
            or data["failed"]
            or len({r["id"] for r in data["checks"] if r["passed"]}) != 22
        ):
            failed.append("HTTP coverage")
    for name in ("node", "openssl", "ruff", "mypy"):
        if not shutil.which(name):
            missing.append(name)
    if not any(n in missing for n in ("node", "openssl", "ruff", "mypy")):
        compare = args.profile == "release" and Path("SHA256SUMS").exists()
        if run(
            "build.log",
            sys.executable,
            "build.py",
            "--quality",
            *(["--compare"] if compare else []),
        ):
            if "skipped" in (out / "build.log").read_text():
                missing.append("skipped unittest")
            for line in Path("SHA256SUMS").read_text().splitlines():
                expected, filename = line.split("  ")
                if digest(Path(filename)) != expected:
                    failed.append(filename)
            shutil.copy2("SHA256SUMS", out / "hashes.txt")
    if args.profile == "release":
        if dirty or git("status", "--porcelain") or git("rev-parse", "HEAD") != sha:
            failed.append("tree")
        if os.getenv("CHROME") and shutil.which("node"):
            run("browser.log", "node", "qa_browser.cjs")
        else:
            missing.append("CHROME")
        if shutil.which("firefox"):
            run("firefox.log", sys.executable, "firefox_test.py")
        else:
            missing.append("Firefox")
        public = os.getenv("OPENMATH_PUBLIC_KEY")
        sig = Path("SHA256SUMS.sig")
        if not public or not sig.exists():
            missing.append("owner signature")
        else:
            run(
                "signature.log",
                "openssl",
                "dgst",
                "-sha256",
                "-verify",
                public,
                "-signature",
                sig,
                "SHA256SUMS",
            )
        for proof in (
            "platforms",
            "routes",
            "acceptance",
            "rollback",
            "disaster",
            "pilot",
            "qa",
            "owner",
        ):
            path = out / "approved" / (proof + ".json")
            if (
                not path.exists()
                or not public
                or not Path(str(path) + ".sig").is_file()
            ):
                missing.append(proof)
                continue
            if not run(
                proof + ".log",
                "openssl",
                "dgst",
                "-sha256",
                "-verify",
                public,
                "-signature",
                str(path) + ".sig",
                path,
            ):
                continue
            record = json.loads(path.read_bytes())
            if (
                record.get("gitSHA") != sha
                or record.get("manifest") != digest(Path("SHA256SUMS"))
                or record.get("status") != "PASS"
                or record.get("group") != proof
                or not record.get("evidence")
            ):
                failed.append(proof)
    code = 1 if failed else 2 if missing else 0
    report = dict(
        utc=datetime.now(UTC).isoformat(),
        gitSHA=sha,
        dirty=dirty,
        profile=args.profile,
        failed=failed,
        missing=missing,
        exit=code,
    )
    (out / "summary.json").write_text(json.dumps(report, indent=2))
    print(report)
    return code


if __name__ == "__main__":
    sys.exit(main())
