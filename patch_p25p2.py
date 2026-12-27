#!/usr/bin/env python3
"""Strict stereo on the P25p2 playback path; leave mono and WAV unchanged."""
from pathlib import Path
import sys
ANCHOR = "        dsd_output_s16_block(opts, state, stereo, BLOCK_FRAMES, 2);"
REPLACEMENT = """        /* OWRX_P25P2_STRICT_STEREO: each playback channel follows its own audible verdict. */
        short routed[BLOCK_FRAMES * 2];
        audio_mix_interleave_stereo_s16(left, right, BLOCK_FRAMES, !audible[0], !audible[1], routed);
        dsd_output_s16_block(opts, state, routed, BLOCK_FRAMES, 2);"""
def patch(source):
    if source.count(ANCHOR)!=1 or "OWRX_P25P2_STRICT_STEREO" in source:
        raise ValueError("unexpected P25p2 mixer source")
    return source.replace(ANCHOR,REPLACEMENT)
if __name__=="__main__":
    path=Path(sys.argv[1]);path.write_text(patch(path.read_text()))
