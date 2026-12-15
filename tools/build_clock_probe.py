"""离线构建 ProjectPilot 0.0.3 空服时钟探针暂存目录（不部署、不覆盖）。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "northstar" / "drafts" / "clock_probe_0.0.3"
PLACEHOLDER = "__PP_CLOCK_BATCH_PLACEHOLDER__"
BATCH_RE = re.compile(r"\A[0-9a-f]{32}\Z")
SCRIPT_REL = "mod/scripts/vscripts/pp_clock_probe.gnut"


class BuildError(Exception):
    pass


def build(batch, out_dir):
    if not isinstance(batch, str) or not BATCH_RE.fullmatch(batch):
        raise BuildError("invalid batch id")
    out = Path(out_dir)
    try:
        out_resolved = out.resolve()
        if out_resolved == PACKAGE or PACKAGE in out_resolved.parents:
            raise BuildError("output inside source package")
    except OSError:
        raise BuildError("invalid output path") from None
    if out.exists() or out.is_symlink():
        raise BuildError("output path already exists")
    try:
        manifest_text = (PACKAGE / "mod.json.txt").read_text(encoding="utf-8")
        script_text = (PACKAGE / "pp_clock_probe.gnut.txt").read_text(
            encoding="utf-8"
        )
    except OSError:
        raise BuildError("source package unavailable") from None
    if script_text.count(PLACEHOLDER) != 1:
        raise BuildError("candidate placeholder invalid")
    script = script_text.replace(PLACEHOLDER, batch)
    if PLACEHOLDER in script or '"draft_only"' in script:
        raise BuildError("candidate placeholder invalid")
    try:
        manifest_data = json.loads(manifest_text)
    except ValueError:
        raise BuildError("candidate manifest invalid") from None
    scripts = manifest_data.get("Scripts")
    if (
        manifest_data.get("Version") != "0.0.3"
        or not isinstance(scripts, list)
        or len(scripts) != 1
        or scripts[0].get("Path") != "pp_clock_probe.gnut"
    ):
        raise BuildError("candidate manifest invalid")
    manifest_data["Description"] = (
        "Project Pilot clock probe 0.0.3 (offline staged; not deployed)."
    )
    manifest = json.dumps(manifest_data, ensure_ascii=False, indent=2) + "\n"
    script_path = out / SCRIPT_REL
    manifest_path = out / "mod.json"
    try:
        out.mkdir(parents=True, exist_ok=False)
        script_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(manifest)
        with script_path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(script)
    except OSError:
        raise BuildError("build io error") from None
    return {
        "version": manifest_data["Version"],
        "batch": batch,
        "files": {
            "mod.json": hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
            SCRIPT_REL: hashlib.sha256(script.encode("utf-8")).hexdigest(),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        result = build(args.batch, args.out)
    except BuildError as error:
        print(str(error))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
