"""Enable an isolated experimental config on a patched COPY only."""
import json
import tempfile
from diagnose17 import HERE, CONFIG


def enable(e, **options):
    c = json.loads(CONFIG.with_name("config_motion_90_v1_frozen.json").read_bytes())
    settings = json.loads((HERE / "settings17.json").read_bytes())
    c["post_kick_trial"] = dict(settings, **options)
    with tempfile.TemporaryDirectory() as folder:
        path = type(HERE)(folder) / "temp.json"
        path.write_text(json.dumps(c), encoding="utf8")
        e.reload(path)
        if not hasattr(e, "kick_slide_age"):
            raise RuntimeError("apply coast17.patch to a clean copy first")
    return e


if __name__ == "__main__":
    import diagnose17 as d
    e = enable(d.arena())
    d.arena = lambda: e
    d.main()
