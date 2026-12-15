"""离线构建 ProjectPilot 0.0.3 空服时钟探针暂存目录（固定暂存根，不部署、不覆盖）。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "northstar" / "drafts" / "clock_probe_0.0.3"
DEFAULT_STAGE_ROOT = ROOT / "logs" / "clock_probe_staging"
STAGE_ROOT = DEFAULT_STAGE_ROOT
PLACEHOLDER = "__PP_CLOCK_BATCH_PLACEHOLDER__"
BATCH_RE = re.compile(r"\A[0-9a-f]{32}\Z")
SCRIPT_REL = "mod/scripts/vscripts/pp_clock_probe.gnut"
EXPECTED_COMMANDS = (
    ("pp_clock_start", "PP_Clock_StartCommand", "SERVER"),
    ("pp_clock_stop", "PP_Clock_StopCommand", "SERVER"),
)
EXPECTED_CALLBACK = {
    "After": "PP_Observation_Init",
    "Destroy": "PP_Clock_Destroy",
}


class BuildError(Exception):
    pass


def _is_reparse(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attributes = getattr(info, "st_file_attributes", 0)
    flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attributes & flag) or os.path.islink(path)


def _safe_stage_root():
    root = Path(STAGE_ROOT)
    parent = root.parent
    if _is_reparse(root) or _is_reparse(parent):
        raise BuildError("staging root invalid")
    try:
        resolved = root.resolve()
        repo = ROOT.resolve()
        if resolved == repo or repo in resolved.parents:
            if _is_reparse(repo) or _is_reparse(repo / "logs"):
                raise BuildError("staging root invalid")
    except OSError:
        raise BuildError("staging root invalid") from None
    if root.exists() or root.is_symlink():
        if not root.is_dir():
            raise BuildError("staging root invalid")
        return root
    if not parent.is_dir():
        raise BuildError("staging root invalid")
    try:
        root.mkdir()
    except OSError:
        raise BuildError("staging root invalid") from None
    if _is_reparse(root) or not root.is_dir():
        raise BuildError("staging root invalid")
    return root


def _load_sources():
    try:
        manifest_text = (PACKAGE / "mod.json.txt").read_text(
            encoding="utf-8"
        )
        script_text = (PACKAGE / "pp_clock_probe.gnut.txt").read_text(
            encoding="utf-8"
        )
    except (OSError, UnicodeError):
        raise BuildError("source package unavailable") from None
    try:
        manifest_data = json.loads(manifest_text)
    except (ValueError, RecursionError):
        raise BuildError("candidate manifest invalid") from None
    if not isinstance(manifest_data, dict):
        raise BuildError("candidate manifest invalid")
    if manifest_data.get("Version") != "0.0.3":
        raise BuildError("candidate manifest invalid")
    commands = manifest_data.get("ConCommands")
    if not isinstance(commands, list) or len(commands) != len(EXPECTED_COMMANDS):
        raise BuildError("candidate manifest invalid")
    actual_commands = []
    for command in commands:
        if not isinstance(command, dict):
            raise BuildError("candidate manifest invalid")
        actual_commands.append((
            command.get("Name"), command.get("Function"), command.get("Context")
        ))
    if tuple(actual_commands) != EXPECTED_COMMANDS:
        raise BuildError("candidate manifest invalid")
    scripts = manifest_data.get("Scripts")
    if not isinstance(scripts, list) or len(scripts) != 1:
        raise BuildError("candidate manifest invalid")
    script_manifest = scripts[0]
    if not isinstance(script_manifest, dict):
        raise BuildError("candidate manifest invalid")
    if (
        script_manifest.get("Path") != "pp_clock_probe.gnut"
        or script_manifest.get("RunOn") != "SERVER && MP"
        or script_manifest.get("ServerCallback") != EXPECTED_CALLBACK
    ):
        raise BuildError("candidate manifest invalid")
    if script_text.count(PLACEHOLDER) != 1:
        raise BuildError("candidate placeholder invalid")
    return manifest_data, script_text


def build(batch):
    if not isinstance(batch, str) or not BATCH_RE.fullmatch(batch):
        raise BuildError("invalid batch id")
    manifest_data, script_text = _load_sources()
    script = script_text.replace(PLACEHOLDER, batch)
    if PLACEHOLDER in script or '"draft_only"' in script:
        raise BuildError("candidate placeholder invalid")
    manifest_data["Description"] = (
        "Project Pilot clock probe 0.0.3 (offline staged; not deployed)."
    )
    manifest = json.dumps(manifest_data, ensure_ascii=False, indent=2) + "\n"
    try:
        script_bytes = script.encode("utf-8")
        manifest_bytes = manifest.encode("utf-8")
    except UnicodeError:
        raise BuildError("candidate manifest invalid") from None
    root = _safe_stage_root()
    out = root / batch
    if out.parent != root or out.name != batch:
        raise BuildError("invalid output path")
    if out.exists() or out.is_symlink() or _is_reparse(out):
        raise BuildError("output path already exists")
    script_path = out / SCRIPT_REL
    manifest_path = out / "mod.json"
    created = False
    created_files = []
    try:
        out.mkdir(exist_ok=False)
        created = True
        if _is_reparse(out):
            raise BuildError("output path invalid")
        script_path.parent.mkdir(parents=True, exist_ok=True)
        with script_path.open("xb") as stream:
            created_files.append(script_path)
            stream.write(script_bytes)
        with manifest_path.open("xb") as stream:
            created_files.append(manifest_path)
            stream.write(manifest_bytes)
    except (OSError, BuildError) as error:
        if created and not _is_reparse(out):
            for path in reversed(created_files):
                try:
                    path.unlink()
                except OSError:
                    pass
            for directory in (
                script_path.parent,
                script_path.parent.parent,
                script_path.parent.parent.parent,
                out,
            ):
                try:
                    directory.rmdir()
                except OSError:
                    pass
        if isinstance(error, BuildError):
            raise
        raise BuildError("build io error") from None
    return {
        "version": manifest_data["Version"],
        "batch": batch,
        "files": {
            "mod.json": hashlib.sha256(manifest_bytes).hexdigest(),
            SCRIPT_REL: hashlib.sha256(script_bytes).hexdigest(),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    args = parser.parse_args(argv)
    try:
        result = build(args.batch)
    except BuildError as error:
        print(str(error))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
