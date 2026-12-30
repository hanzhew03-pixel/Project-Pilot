"""Score all public development bundles using one ordering per run."""
import json
from pathlib import Path
import sys


def main(arena):
    sys.path.insert(0, str(arena))
    import ab_replay11 as ab
    config = arena / "config_candidate_substep11.json"
    data = Path(__file__).resolve().parent
    for key in (False, True):
        passed = count = 0
        for name in ("host12", "general12", "lead13", "cone13", "slow13",
                     "rate13", "span13", "wide14", "opposite14", "fixed14"):
            trials = json.loads((data / (name + ".json")).read_bytes())
            row = ab.evaluate_host_bundle(trials, config, key_yaw_order=key)["config_a"]
            passed += row["passed_90"]
            count += row["trials"]
            print(name, row["passed_90"], "/", row["trials"], row["mae"])
        print("key" if key else "step", passed, "/", count)
    trials = json.loads((data / "wall12.json").read_bytes())
    row = ab.evaluate_wall12_bundle(trials, config)["config_a"]
    print("wall12", row["passed_90"], "/", row["trials"], row["mae"])


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
