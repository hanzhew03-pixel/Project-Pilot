"""Optional offline staging for a subsequent server-log capture, never auto-deploy."""
from tools.stage_jump_probe import stage, ROOT

BLOCK = r'''            vector eyeRaw = player.EyeAngles()
            bool jumpHeld = player.IsInputCommandHeld( IN_JUMP )
            bool poseCrouched = player.IsCrouched()
            printl( format( "PP_EXTRA_1 {\"session\":\"%s\",\"seq\":%d,\"time_s\":%.6f,\"eye_raw\":[%.4f,%.4f,%.4f],\"jump_down\":%s,\"crouched\":%s}",
                file.session, file.seq, now, eyeRaw.x, eyeRaw.y, eyeRaw.z,
                PP_Live_Bool( jumpHeld ), PP_Live_Bool( poseCrouched ) ) )
'''


def add_extra(text):
    marker = "            file.streamLines.append"
    if text.count(marker) != 1 or "PP_EXTRA_1" in text:
        raise ValueError("unexpected probe")
    return text.replace(marker, BLOCK + marker)


if __name__ == "__main__":
    print(stage(transform=add_extra).relative_to(ROOT))
