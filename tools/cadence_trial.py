"""Prepare an isolated probe or verify one completed aggregate. Never launch a game."""
import argparse
import json
from pathlib import Path
import sys

from tools.cadence_probe import render, stage, summarize
from tools.cadence_preflight import candidate_text, init_record
from tools.stage_jump_probe import SCRIPT

# Report 066: connection ~11 s, dropship ~15 s. Reserve room for six
# windows before the independent host begins shutdown at 55 s.
READY_TIMEOUT = 22
WINDOW = 3
RESULT_NAME = "pp_cadence_result.txt"


def trial_files(batch):
    files = render(batch)
    source = candidate_text(batch)
    # A private lobby can precede the match. Never consume the one-shot
    # permission on a lobby spawn or use a lobby spawn to start sampling.
    respawn = "void function PP_Cadence_Respawn( entity player )\n{"
    if source.count(respawn) != 1:
        raise ValueError("unexpected respawn callback")
    source = source.replace(respawn, respawn + '\n    if ( GetMapName() != "mp_angel_city" )\n        return')
    # Only the pre-measurement timeout changes. Still require a live sole
    # player throughout and the same continuous 1.2 s of stable ground.
    old = "if ( !PP_Cadence_Allowed( player ) || Time() - entered > 12.0 )"
    if source.count(old) != 1:
        raise ValueError("unexpected readiness guard")
    source = source.replace(old, """if ( !PP_Cadence_Allowed( player ) )
        {
            PP_Cadence_Stop( "initial_context" )
            return
        }
        if ( Time() - entered > %d.0 )""" % READY_TIMEOUT)
    window = "while ( prev - start < 6.0 )"
    if source.count(window) != 1:
        raise ValueError("unexpected measurement window")
    source = source.replace(window, f"while ( prev - start < {WINDOW}.0 )")
    # Keep START/READY/WIN/DONE as independent server log records. Collect
    # the same records in memory; no file writes or formatting per sample.
    if source.count("printl(") != 5 or source.count("bool used = false") != 1:
        raise ValueError("unexpected probe template")
    source = source.replace("bool used = false", 'string summary = ""\n    bool used = false')
    source = source.replace("printl(", "PP_Cadence_Emit(")
    callback = "void function PP_Cadence_Stop( string reason )"
    if source.count(callback) != 1:
        raise ValueError("missing stop callback")
    emit = r'''void function PP_Cadence_Emit( string line )
{
    file.summary += line + "\n"
    printl( line )
    if ( !file.active )
    {
        try
        {
            NSSaveFile( "pp_cadence_result.txt", file.summary )
        }
        catch ( ex )
        {
            printl( PP_CAD_PREFIX + "STOP save_failed" )
        }
    }
}

'''
    # Switch to inactive before recording either terminal event, including
    # a respawn interrupt. A second stop cannot overwrite an existing result.
    stop = '''    if ( file.active )
        PP_Cadence_Emit( PP_CAD_PREFIX + "STOP " + reason )
    file.active = false'''
    if source.count(stop) != 1 or 'file.active = false\n    PP_Cadence_Emit( PP_CAD_PREFIX + "DONE" )' not in source:
        raise ValueError("unexpected terminal paths")
    source = source.replace(callback, emit + callback).replace(stop, '''    if ( !file.active )
        return
    file.active = false
    PP_Cadence_Emit( PP_CAD_PREFIX + "STOP " + reason )''')
    source = source.replace("No commands, input, per-row log or save files.",
                            "No commands or input. Init/terminal writes only.")
    files[SCRIPT] = source.encode("utf-8")
    path = Path("mod.json")
    manifest = json.loads(files[path])
    manifest["Version"] = "0.1.3"
    files[path] = json.dumps(manifest, indent=2).encode("utf-8")
    return files


def check_result(raw, batch):
    """Accept only complete records from the current attempt, never mixed logs."""
    init_record(batch)  # enforce the same batch format as the init marker
    if len(raw) > 4096 or not raw.endswith(b"\n"):
        raise ValueError("incomplete or oversized result")
    text = raw.decode("ascii").replace("\r\n", "\n")
    lines = text[:-1].split("\n")
    prefix = "PP_CAD1 " + batch + " "
    if any(not line.startswith(prefix) or not line.isprintable() or
           line != line.strip() or line.count("PP_CAD1") != 1 for line in lines):
        raise ValueError("invalid or mixed result")
    if any(line.startswith(prefix + "STOP ") for line in lines):
        raise ValueError("probe stopped")
    if len(lines) != 9:
        raise ValueError("wrong number of records")
    return summarize(lines, batch, window=WINDOW)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--stage", action="store_true")
    group.add_argument("--check", metavar="BATCH", help="read result bytes from stdin")
    args = parser.parse_args()
    try:
        out = stage(renderer=trial_files) if args.stage else check_result(sys.stdin.buffer.read(4097), args.check)
    except (ValueError, OSError) as error:
        parser.exit(2, "cadence trial: " + (str(error) if type(error) is ValueError else "encoding or I/O failure") + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
