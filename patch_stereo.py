#!/usr/bin/env python3
"""Strict DMR stereo: preserve zeroed muted channel, do not duplicate the other."""
from pathlib import Path
import sys

COMMIT = "d2f02d879de8e135577a4864c8c90cdcbb75eb0c"
MARKER = "OWRX_STRICT_STEREO"
HELPERS = ("dsd_ss3_should_copy_right_to_left", "dsd_ss3_should_copy_left_to_right")

def patch(source):
    if MARKER in source:
        raise ValueError("already patched")
    for name in HELPERS:
        anchor = f"static int\n{name}(const dsd_opts* opts, const dsd_state* state, int pref, int encL, int encR) {{"
        if source.count(anchor) != 1:
            raise ValueError("Unexpected DSD-NEO mixer source: " + name)
        source = source.replace(anchor, anchor + "\n    /* OWRX_STRICT_STEREO: only DMR stereo output; retain source mute gates. */\n"
            "    if (opts->pulse_digi_out_channels == 2) {\n        return 0;\n    }")
    return source

if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.write_text(patch(path.read_text()))
    print("Patched strict stereo routing in copied DSD-NEO source.")
