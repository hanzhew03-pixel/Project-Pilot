"""向 logs/ 下的合成文件独立写入 PP_CLOCK_V1 样例行。"""
import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.clock_incremental import write_synthetic_clock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--run", required=True)
    parser.add_argument("--count", type=int, default=31)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()
    try:
        result = write_synthetic_clock(
            args.file, args.run,
            count=args.count, interval_s=args.interval,
        )
    except (OSError, ValueError):
        print("无法写入合成文件")
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
