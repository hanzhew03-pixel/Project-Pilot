"""Prepare a new local staging directory only. No deployment or launch."""
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "northstar/mods/ProjectPilot.LiveObservation"
SCRIPT = Path("mod/scripts/vscripts/pp_live_observation.gnut")


def render(text):
    # Sample every server script frame. Keep file writes below the old rate
    # at 60 Hz. The rolling stream contains overlapping batches, not single rows.
    for old, new in (
        ("PP_LIVE_MAX_TOTAL_SECONDS = 660.0", "PP_LIVE_MAX_TOTAL_SECONDS = 28.0"),
        ("PP_LIVE_INTERVAL = 0.05", "PP_LIVE_INTERVAL = 0.0"),
        ("        wait 0\n", "        WaitFrame()\n"),
        ("if ( file.saveOk )", "if ( file.saveOk && file.seq % 6 == 0 )"),
        ("if ( !IsValid( player ) )\n        {\n            file.active = false",
         "if ( !IsValid( player ) || !IsAlive( player ) )\n        {\n            file.active = false"),
    ):
        if text.count(old) != 1:
            raise ValueError("source changed")
        text = text.replace(old, new)
    return text


def stage(*, transform=None):
    text = render((SOURCE / SCRIPT).read_text(encoding="utf-8"))
    if transform is not None:
        text = transform(text)
    folder = ROOT / "logs"
    folder.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="jump_", dir=folder)) / SOURCE.name
    (dest / SCRIPT).parent.mkdir(parents=True)
    (dest / SCRIPT).write_text(text, encoding="utf-8")
    (dest / "mod.json").write_bytes((SOURCE / "mod.json").read_bytes())
    return dest


if __name__ == "__main__":
    print(stage().relative_to(ROOT))
