"""Render the P-1 switch and cabinet resonances as mono PCM (no external samples)."""
import math
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "package/theme/sound/default"
RATE = 32000

# Contact time, fundamental, ring decay, gain, noisy fraction
EVENTS = {
    "key": [(0, 510, .009, .17, .45), (.018, 211, .012, .08, .24)],
    "confirm": [(0, 320, .016, .19, .4), (.042, 660, .07, .105, .02)],
    "insert": [(0, 200, .047, .12, .8), (.084, 119, .055, .34, .22),
               (.101, 420, .014, .19, .5), (.145, 82, .08, .14, .1)],
    "eject": [(0, 155, .032, .29, .24), (.038, 820, .026, .12, .22),
              (.089, 284, .058, .15, .32), (.162, 476, .013, .13, .64)],
    "error": [(0, 138, .11, .22, .05), (.16, 104, .15, .23, .04)],
    "boot": [(0, 389, .018, .26, .5), (.05, 108, .08, .28, .12),
             (.073, 54, .45, .17, .01), (.196, 740, .015, .07, .65)],
}


def render(name, contacts):
    rng = random.Random(name)
    pcm = bytearray()
    end = max(start + decay * 7 for start, _, decay, _, _ in contacts)
    for i in range(int(RATE * end)):
        value = 0
        for start, hz, decay, gain, noise in contacts:
            t = i / RATE - start
            if t < 0:
                continue
            phase = math.tau * hz * t
            ring = math.sin(phase) + .31 * math.sin(2.74 * phase)
            grit = rng.uniform(-1, 1) * math.exp(-110 * t)
            value += gain * min(1, t * 1800) * math.exp(-t / decay) * (
                (1 - noise) * ring + noise * grit)
        pcm.extend(struct.pack("<h", round(32767 * value)))
    with wave.open(str(ROOT / (name + ".wav")), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        out.writeframes(pcm)


if __name__ == "__main__":
    for event, layers in EVENTS.items():
        render(event, layers)
