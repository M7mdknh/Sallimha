"""The video's sound, synthesised here (no samples, nothing to license): a soft music bed and the interface cues that
promo.html lists in SOUNDS (taps, typing, sent and received messages, the notification, whooshes, success chimes).

    uv run --with numpy python marketing/video/audio.py sounds.json 46 out.wav
"""

import json
import sys
import wave

import numpy as np

SR = 48_000
rng = np.random.default_rng(7)


def t_axis(seconds: float) -> np.ndarray:
    return np.arange(int(SR * seconds)) / SR


def env(n: int, attack: float, decay: float) -> np.ndarray:
    """Linear attack, exponential decay (seconds to fall to ~1/e^5)."""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-5 * np.maximum(t - attack, 0) / max(decay, 1e-4))


def tone(freq: float, seconds: float, attack=.003, decay=.2, partials=((1, 1),)) -> np.ndarray:
    t = t_axis(seconds)
    wave_ = sum(w * np.sin(2 * np.pi * freq * m * t) for m, w in partials)
    return wave_ * env(len(t), attack, decay)


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # one-pole; short buffers only
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def noise(seconds: float) -> np.ndarray:
    return rng.standard_normal(int(SR * seconds))


# --- interface cues -----------------------------------------------------------------------------------------------------

def tap() -> np.ndarray:
    click = noise(.012) * env(int(SR * .012), .0005, .004) * .5
    body = tone(1800, .05, decay=.025) * .35
    out = np.zeros(int(SR * .05))
    out[:len(click)] += click
    return out + body


def type_(dur: float) -> np.ndarray:
    """Soft key ticks, one every ~68 ms for the time a field is being filled."""
    out = np.zeros(int(SR * (dur + .05)))
    for k in np.arange(0, dur, .068):
        tick = tone(rng.uniform(2600, 3200), .02, decay=.008) * .08
        tick[:int(SR * .008)] += noise(.008) * env(int(SR * .008), .0003, .003) * rng.uniform(.18, .28)
        i = int(max(k + rng.uniform(-.01, .01), 0) * SR)
        tick = tick[:len(out) - i]
        out[i:i + len(tick)] += tick
    return out


def send() -> np.ndarray:
    t = t_axis(.16)
    f = 500 + 1500 * (t / t[-1]) ** 1.5
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), .01, .09)
    return x * .35


def receive() -> np.ndarray:
    a = tone(988, .09, decay=.06, partials=((1, 1), (2, .25))) * .4
    b = tone(1319, .16, decay=.1, partials=((1, 1), (2, .2))) * .4
    out = np.zeros(int(SR * .26))
    out[:len(a)] += a
    out[int(SR * .07):int(SR * .07) + len(b)] += b
    return out


def notify() -> np.ndarray:
    bell = ((1, 1), (2.76, .35), (5.4, .12))
    a = tone(1568, 1.0, decay=.7, partials=bell) * .32
    b = tone(2093, 1.0, decay=.7, partials=bell) * .28
    out = np.zeros(int(SR * 1.2))
    out[:len(a)] += a
    out[int(SR * .12):int(SR * .12) + len(b)] += b
    return out


def alert() -> np.ndarray:  # a new request on the valet's list
    out = np.zeros(int(SR * .5))
    for k, f in enumerate((880, 1175)):
        x = tone(f, .35, decay=.25, partials=((1, 1), (3, .15))) * .3
        i = int(SR * .11 * k)
        out[i:i + len(x)] += x
    return out


def success() -> np.ndarray:
    out = np.zeros(int(SR * .9))
    for k, f in enumerate((1047, 1319, 1568)):
        x = tone(f, .6, decay=.45, partials=((1, 1), (2, .2))) * .26
        i = int(SR * .085 * k)
        out[i:i + len(x)] += x
    return out


def whoosh() -> np.ndarray:
    n = noise(.42)
    shaped = lowpass(n, 1800) * np.sin(np.pi * np.linspace(0, 1, len(n))) ** 2
    return shaped * .5


def intro() -> np.ndarray:
    out = np.zeros(int(SR * 2.2))
    for k, f in enumerate((587, 740, 880, 1175)):
        x = tone(f, 1.6, attack=.02, decay=1.2, partials=((1, 1), (2, .3), (3, .1))) * .18
        i = int(SR * .12 * k)
        out[i:i + len(x)] += x
    return out


CUES = {"tap": tap, "send": send, "receive": receive, "notify": notify, "alert": alert, "success": success,
        "whoosh": whoosh, "intro": intro, "outro": intro}


# --- music bed: 96 BPM, D major, I–vi–IV–V with a soft pluck and a light pulse -------------------------------------------

def music(seconds: float) -> np.ndarray:
    beat = 60 / 96
    bar = 4 * beat
    chords = [(62, 66, 69, 73), (59, 62, 66, 69), (55, 59, 62, 66), (57, 61, 64, 67)]  # Dmaj7 Bm7 Gmaj7 A7
    midi = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    out = np.zeros(int(SR * (seconds + 2)))
    t_bar = 0.0
    k = 0
    while t_bar < seconds:
        chord = chords[k % 4]
        # pad
        for m in chord:
            x = tone(midi(m - 12), bar + .4, attack=.35, decay=bar * 1.2, partials=((1, 1), (2, .18))) * .05
            x += tone(midi(m - 12) * 1.003, bar + .4, attack=.35, decay=bar * 1.2) * .03
            i = int(SR * t_bar)
            out[i:i + len(x)] += x[:len(out) - i]
        # bass on beats 1 and 3
        for b in (0, 2):
            x = tone(midi(chord[0] - 24), beat * 1.6, attack=.01, decay=.5, partials=((1, 1), (2, .3))) * .12
            i = int(SR * (t_bar + b * beat))
            out[i:i + len(x)] += x[:len(out) - i]
        # pluck arpeggio in eighths
        pattern = [0, 2, 1, 3, 2, 1, 3, 2]
        for s, idx in enumerate(pattern):
            x = tone(midi(chord[idx] + 12), .35, attack=.002, decay=.18, partials=((1, 1), (2, .4), (3, .12))) * .055
            i = int(SR * (t_bar + s * beat / 2))
            out[i:i + len(x)] += x[:len(out) - i]
        # pulse: soft kick on 1 and 3, shaker on the off-beats
        for b in range(4):
            i = int(SR * (t_bar + b * beat))
            if b % 2 == 0:
                tk = t_axis(.18)
                f = 110 * np.exp(-tk * 18) + 45
                kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tk), .002, .12) * .22
                out[i:i + len(kick)] += kick[:len(out) - i]
            j = int(SR * (t_bar + b * beat + beat / 2))
            sh = noise(.05) * env(int(SR * .05), .005, .02) * .025
            out[j:j + len(sh)] += sh[:len(out) - j]
        t_bar += bar
        k += 1
    out = out[:int(SR * seconds)]
    fade = np.ones_like(out)
    fi, fo = int(SR * 1.2), int(SR * 2.5)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    return out * fade


def main() -> None:
    cues_file, seconds, out_file = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    cues = json.load(open(cues_file))
    mix = music(seconds) * .55
    fx = np.zeros_like(mix)
    for c in cues:
        x = type_(c.get("dur", .45)) if c["kind"] == "type" else CUES[c["kind"]]()
        i = int(SR * c["t"])
        if i >= len(fx):
            continue
        x = x[:len(fx) - i]
        fx[i:i + len(x)] += x
    mix = mix + fx * .9
    mix = np.tanh(mix * 1.1) * .9  # gentle limiter
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(out_file, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    main()
