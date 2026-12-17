"""离线生成一份动作观测 v2 草稿临时文本副本（不部署、不覆盖、不生成可加载目录）。

每轮生成一次性 32 位小写十六进制随机标识，填入草稿文本副本的
PP_MV2_BATCH_TOKEN 占位符，并把预期 batch/run_id 单独写入 expected.json。
输出只含 .txt/.json 文本，位于固定已忽略的 logs/ 暂存根下。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "northstar" / "drafts" / "motion_v2_0.1.0"
DEFAULT_STAGE_ROOT = ROOT / "logs" / "motion_v2_draft_staging"
STAGE_ROOT = DEFAULT_STAGE_ROOT
PLACEHOLDER = "__PP_MV2_BATCH_TOKEN_PLACEHOLDER__"
TOKEN_RE = re.compile(r"\A[0-9a-f]{32}\Z")
SCRIPT_NAME = "pp_motion_v2.gnut.txt"
EXPECTED_NAME = "expected.json"
EXPECTED_COMMANDS = (
    ("pp_motion_v2_start", "PP_MV2_StartCommand", "SERVER"),
    ("pp_motion_v2_stop", "PP_MV2_StopCommand", "SERVER"),
)
EXPECTED_CALLBACK = {
    "After": "PP_MV2_Init",
    "Destroy": "PP_MV2_Destroy",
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
        manifest_text = (PACKAGE / "mod.json.txt").read_text(encoding="utf-8")
        script_text = (PACKAGE / "pp_motion_v2.gnut.txt").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise BuildError("source package unavailable") from None
    try:
        manifest_data = json.loads(manifest_text)
    except (ValueError, RecursionError):
        raise BuildError("draft manifest invalid") from None
    if not isinstance(manifest_data, dict):
        raise BuildError("draft manifest invalid")
    if (manifest_data.get("Name") != "ProjectPilot.MotionV2Draft"
            or manifest_data.get("Version") != "0.1.0"):
        raise BuildError("draft manifest invalid")
    commands = manifest_data.get("ConCommands")
    if not isinstance(commands, list) or len(commands) != len(EXPECTED_COMMANDS):
        raise BuildError("draft manifest invalid")
    actual_commands = []
    for command in commands:
        if not isinstance(command, dict):
            raise BuildError("draft manifest invalid")
        actual_commands.append((
            command.get("Name"), command.get("Function"), command.get("Context")
        ))
    if tuple(actual_commands) != EXPECTED_COMMANDS:
        raise BuildError("draft manifest invalid")
    scripts = manifest_data.get("Scripts")
    if not isinstance(scripts, list) or len(scripts) != 1:
        raise BuildError("draft manifest invalid")
    script_manifest = scripts[0]
    if not isinstance(script_manifest, dict):
        raise BuildError("draft manifest invalid")
    if (script_manifest.get("Path") != "pp_motion_v2.gnut"
            or script_manifest.get("RunOn") != "SERVER && MP"
            or script_manifest.get("ServerCallback") != EXPECTED_CALLBACK):
        raise BuildError("draft manifest invalid")
    if script_text.count(PLACEHOLDER) != 1:
        raise BuildError("draft placeholder invalid")
    declaration = 'const string PP_MV2_BATCH_TOKEN = "' + PLACEHOLDER + '"'
    if declaration not in script_text:
        raise BuildError("draft placeholder invalid")
    return manifest_data, script_text


def build(token=None):
    """填入一次性 token 并写临时文本副本；预期 batch/run_id 单独保存在 expected.json。"""
    if token is None:
        token = secrets.token_hex(16)
    if (not isinstance(token, str) or TOKEN_RE.fullmatch(token) is None
            or token == PLACEHOLDER):
        raise BuildError("invalid token")

    manifest_data, script_text = _load_sources()
    script = script_text.replace(PLACEHOLDER, token)
    if PLACEHOLDER in script or script.count(token) != 1:
        raise BuildError("draft placeholder invalid")

    batch = "m2b_" + token
    run_id = "m2r_" + token
    expected = {
        "batch": batch,
        "run_id": run_id,
        "token": token,
        "source": "offline_generator",
    }
    expected_bytes = (json.dumps(expected, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        script_bytes = script.encode("utf-8")
    except UnicodeError:
        raise BuildError("draft text invalid") from None

    root = _safe_stage_root()
    out = root / token
    if out.parent != root or out.name != token:
        raise BuildError("invalid output path")
    issued_dir = root / ".issued"
    marker = issued_dir / token
    if marker.exists() or marker.is_symlink():
        raise BuildError("token already used")
    if out.exists() or out.is_symlink() or _is_reparse(out):
        raise BuildError("output path already exists")

    script_path = out / SCRIPT_NAME
    expected_path = out / EXPECTED_NAME
    marker_created = False
    out_created = False
    created_files = []
    try:
        if issued_dir.exists() or issued_dir.is_symlink():
            if not issued_dir.is_dir() or _is_reparse(issued_dir):
                raise BuildError("staging root invalid")
        else:
            issued_dir.mkdir(exist_ok=False)
        if _is_reparse(issued_dir) or not issued_dir.is_dir():
            raise BuildError("staging root invalid")
        with marker.open("xb") as stream:
            marker_created = True
            stream.write((batch + "\n").encode("utf-8"))
        out.mkdir(exist_ok=False)
        out_created = True
        if _is_reparse(out):
            raise BuildError("output path invalid")
        with script_path.open("xb") as stream:
            created_files.append(script_path)
            stream.write(script_bytes)
        with expected_path.open("xb") as stream:
            created_files.append(expected_path)
            stream.write(expected_bytes)
    except (OSError, BuildError) as error:
        if not _is_reparse(out):
            for path in reversed(created_files):
                try:
                    path.unlink()
                except OSError:
                    pass
            if out_created:
                try:
                    out.rmdir()
                except OSError:
                    pass
        if marker_created:
            try:
                marker.unlink()
            except OSError:
                pass
        if isinstance(error, BuildError):
            raise
        raise BuildError("build io error") from None

    return {
        "version": manifest_data["Version"],
        "token": token,
        "batch": batch,
        "run_id": run_id,
        "files": {
            EXPECTED_NAME: hashlib.sha256(expected_bytes).hexdigest(),
            SCRIPT_NAME: hashlib.sha256(script_bytes).hexdigest(),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        result = build()
    except BuildError as error:
        print(str(error))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
