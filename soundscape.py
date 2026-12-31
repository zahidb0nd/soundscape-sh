#!/usr/bin/env python3
"""
soundscape-sh — Pure-Python procedural ambient audio synthesizer.

Synthesizes rich, seamless stereo WAV soundscapes purely from math:
  - rain     : Voss-McCartney pink noise + soft raindrop transients
  - coffee   : warm bandpass-shaped cafe murmur + occasional ceramic clinks
  - drone    : detuned harmonic analog triad with breathing LFO modulation
  - binaural : stereo L/R sine carrier offset (Alpha/Theta/Gamma focus beats)
  - vinyl    : warm brown noise floor + sparse stochastic dust crackles
  - server   : steady airflow hiss + subtle 60/120 Hz transformer hum

Zero external audio samples. Zero third-party Python dependencies.
"""

from __future__ import annotations

import argparse
import math
import random
import struct
import sys
import wave
from typing import Dict, List, Tuple

PRESETS: Dict[str, str] = {
    "deep-work": "rain:0.55,vinyl:0.25,binaural:0.20",
    "rainy-cafe": "rain:0.50,coffee:0.55,vinyl:0.15",
    "night-coding": "drone:0.45,rain:0.35,vinyl:0.20",
    "cosmic-sleep": "drone:0.65,binaural:0.18",
    "gamma-sprint": "server:0.35,binaural:0.30,rain:0.25",
}


class PinkNoise:
    """Fast Voss-McCartney-inspired 5-pole pink noise filter."""

    def __init__(self, rng: random.Random):
        self.rng = rng
        self.b0 = self.b1 = self.b2 = self.b3 = self.b4 = 0.0

    def next(self) -> float:
        w = self.rng.uniform(-1.0, 1.0)
        self.b0 = 0.99765 * self.b0 + w * 0.0990460
        self.b1 = 0.96300 * self.b1 + w * 0.2965164
        self.b2 = 0.57000 * self.b2 + w * 1.0526913
        self.b3 = 0.18480 * self.b3 + w * 0.1848
        out = (self.b0 + self.b1 + self.b2 + self.b3 + w * 0.5362) * 0.11
        return out


class OnePoleLP:
    def __init__(self, alpha: float):
        self.alpha = alpha
        self.y = 0.0

    def process(self, x: float) -> float:
        self.y += self.alpha * (x - self.y)
        return self.y


def parse_mix(spec: str) -> Dict[str, float]:
    if spec in PRESETS:
        spec = PRESETS[spec]
    mix: Dict[str, float] = {}
    valid = {"rain", "coffee", "drone", "binaural", "vinyl", "server"}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            name, weight_s = part.split(":", 1)
            weight = float(weight_s)
        else:
            name, weight = part, 0.5
        name = name.strip().lower()
        if name not in valid:
            raise ValueError(f"Unknown layer '{name}'. Choose from: {', '.join(sorted(valid))}")
        mix[name] = max(0.0, weight)
    if not mix:
        raise ValueError("Mix must specify at least one layer.")
    return mix


def synthesize(
    mix: Dict[str, float],
    duration: float = 12.0,
    sample_rate: int = 22050,
    seed: int = 42,
    beat_hz: float = 10.0,
    carrier_hz: float = 180.0,
    fade_seconds: float = 1.5,
) -> Tuple[List[float], List[float]]:
    rng = random.Random(seed)
    n_samples = max(1, int(duration * sample_rate))
    fade_len = min(n_samples // 2, int(fade_seconds * sample_rate))

    pink_l = PinkNoise(rng)
    pink_r = PinkNoise(rng)
    rain_lp_l = OnePoleLP(0.18)
    rain_lp_r = OnePoleLP(0.16)
    cafe_lp_l = OnePoleLP(0.08)
    cafe_lp_r = OnePoleLP(0.09)
    air_lp_l = OnePoleLP(0.12)
    air_lp_r = OnePoleLP(0.12)

    brown_l = 0.0
    brown_r = 0.0
    drop_env = 0.0
    drop_pan = 0.5
    drop_phase = 0.0
    drop_freq = 900.0
    clink_env = 0.0
    clink_phase = 0.0
    clink_freq = 2400.0

    w_rain = mix.get("rain", 0.0)
    w_coffee = mix.get("coffee", 0.0)
    w_drone = mix.get("drone", 0.0)
    w_bin = mix.get("binaural", 0.0)
    w_vinyl = mix.get("vinyl", 0.0)
    w_server = mix.get("server", 0.0)

    total_weight = sum(mix.values()) or 1.0
    scale = 0.85 / max(1.0, math.sqrt(total_weight))

    two_pi = 2.0 * math.pi
    left = [0.0] * n_samples
    right = [0.0] * n_samples

    for i in range(n_samples):
        t = i / sample_rate
        l_val = 0.0
        r_val = 0.0

        # Layer: Rain
        if w_rain > 0.0:
            rl = rain_lp_l.process(pink_l.next()) * 1.4
            rr = rain_lp_r.process(pink_r.next()) * 1.4
            swell = 0.75 + 0.25 * math.sin(two_pi * 0.09 * t)
            if drop_env < 0.001 and rng.random() < (14.0 / sample_rate):
                drop_env = rng.uniform(0.15, 0.45)
                drop_pan = rng.uniform(0.15, 0.85)
                drop_freq = rng.uniform(650.0, 1450.0)
                drop_phase = 0.0
            drop_sig = 0.0
            if drop_env >= 0.001:
                drop_sig = math.sin(drop_phase) * drop_env
                drop_phase += two_pi * drop_freq / sample_rate
                drop_env *= 0.9965
            l_val += w_rain * (rl * swell + drop_sig * (1.0 - drop_pan))
            r_val += w_rain * (rr * swell + drop_sig * drop_pan)

        # Layer: Coffee shop murmur
        if w_coffee > 0.0:
            mod1 = 0.6 + 0.4 * math.sin(two_pi * 0.27 * t + 0.4)
            mod2 = 0.6 + 0.4 * math.sin(two_pi * 0.41 * t + 1.9)
            ml = cafe_lp_l.process(rng.uniform(-1.0, 1.0)) * mod1 * 0.75
            mr = cafe_lp_r.process(rng.uniform(-1.0, 1.0)) * mod2 * 0.75
            if clink_env < 0.001 and rng.random() < (0.8 / sample_rate):
                clink_env = rng.uniform(0.12, 0.26)
                clink_freq = rng.uniform(2100.0, 3200.0)
                clink_phase = 0.0
            clink = 0.0
            if clink_env >= 0.001:
                clink = math.sin(clink_phase) * clink_env
                clink_phase += two_pi * clink_freq / sample_rate
                clink_env *= 0.9982
            l_val += w_coffee * (ml + clink * 0.6)
            r_val += w_coffee * (mr + clink * 0.4)

        # Layer: Deep space drone
        if w_drone > 0.0:
            lfo = 0.78 + 0.22 * math.sin(two_pi * 0.07 * t)
            d_l = (
                0.45 * math.sin(two_pi * 55.0 * t)
                + 0.25 * math.sin(two_pi * 82.41 * t + 0.2)
                + 0.18 * math.sin(two_pi * 110.3 * t)
                + 0.10 * math.sin(two_pi * 164.81 * t + 0.7)
            ) * lfo * 0.55
            d_r = (
                0.45 * math.sin(two_pi * 55.15 * t + 0.4)
                + 0.25 * math.sin(two_pi * 82.58 * t)
                + 0.18 * math.sin(two_pi * 109.9 * t + 0.5)
                + 0.10 * math.sin(two_pi * 165.1 * t)
            ) * lfo * 0.55
            l_val += w_drone * d_l
            r_val += w_drone * d_r

        # Layer: Binaural focus beats
        if w_bin > 0.0:
            bl = math.sin(two_pi * carrier_hz * t) * 0.35
            br = math.sin(two_pi * (carrier_hz + beat_hz) * t) * 0.35
            l_val += w_bin * bl
            r_val += w_bin * br

        # Layer: Vinyl crackle + brown floor
        if w_vinyl > 0.0:
            brown_l = (brown_l + 0.025 * rng.uniform(-1.0, 1.0)) / 1.025
            brown_r = (brown_r + 0.025 * rng.uniform(-1.0, 1.0)) / 1.025
            pop = rng.uniform(0.35, 0.85) * rng.choice([-1.0, 1.0]) if rng.random() < (6.0 / sample_rate) else 0.0
            l_val += w_vinyl * (brown_l * 1.1 + pop * 0.35)
            r_val += w_vinyl * (brown_r * 1.1 + pop * 0.30)

        # Layer: Server room fan hum
        if w_server > 0.0:
            hum = 0.22 * math.sin(two_pi * 60.0 * t) + 0.10 * math.sin(two_pi * 120.0 * t)
            al = air_lp_l.process(rng.uniform(-1.0, 1.0)) * 0.45
            ar = air_lp_r.process(rng.uniform(-1.0, 1.0)) * 0.45
            l_val += w_server * (hum + al)
            r_val += w_server * (hum + ar)

        # Envelope fade in/out
        env = 1.0
        if fade_len > 0:
            if i < fade_len:
                env = i / fade_len
            elif i >= n_samples - fade_len:
                env = (n_samples - 1 - i) / fade_len

        # Soft tanh saturation prevents harsh digital clipping
        left[i] = math.tanh(l_val * scale * env)
        right[i] = math.tanh(r_val * scale * env)

    return left, right


def write_wav(path: str, left: List[float], right: List[float], sample_rate: int = 22050) -> None:
    frames = bytearray()
    for l_s, r_s in zip(left, right):
        li = max(-32767, min(32767, int(l_s * 32767)))
        ri = max(-32767, min(32767, int(r_s * 32767)))
        frames.extend(struct.pack("<hh", li, ri))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def ascii_waveform(samples: List[float], width: int = 56) -> str:
    if not samples:
        return ""
    blocks = " .:-=+*#%@"
    step = max(1, len(samples) // width)
    out = []
    for i in range(0, len(samples), step):
        seg = samples[i : i + step]
        peak = max(abs(x) for x in seg)
        idx = min(len(blocks) - 1, int(peak * (len(blocks) - 1) * 1.4))
        out.append(blocks[idx])
        if len(out) >= width:
            break
    return "".join(out)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pure-Python procedural ambient soundscape synthesizer.")
    parser.add_argument("--mix", default="deep-work", help="Preset name or layer:weight list (e.g. rain:0.6,vinyl:0.3)")
    parser.add_argument("--duration", type=float, default=15.0, help="Duration in seconds (default: 15)")
    parser.add_argument("--sample-rate", type=int, default=22050, help="Sample rate in Hz (default: 22050)")
    parser.add_argument("--beat", type=float, default=10.0, help="Binaural offset Hz (e.g. 6=Theta, 10=Alpha, 40=Gamma)")
    parser.add_argument("--carrier", type=float, default=180.0, help="Binaural carrier frequency Hz (default: 180)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    parser.add_argument("--out", default="soundscape.wav", help="Output WAV file path")
    parser.add_argument("--list", action="store_true", help="List built-in presets and layers")
    args = parser.parse_args(argv)

    if args.list:
        print("Built-in presets:")
        for name, spec in PRESETS.items():
            print(f"  {name:<14} -> {spec}")
        print("\nLayers: rain, coffee, drone, binaural, vinyl, server")
        return 0

    try:
        mix = parse_mix(args.mix)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    left, right = synthesize(
        mix,
        duration=args.duration,
        sample_rate=args.sample_rate,
        seed=args.seed,
        beat_hz=args.beat,
        carrier_hz=args.carrier,
    )
    write_wav(args.out, left, right, sample_rate=args.sample_rate)
    print(f"Synthesized {args.duration:.1f}s stereo WAV -> {args.out}")
    print(f"Mix: {mix}")
    print(f"Wave: [{ascii_waveform(left)}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
