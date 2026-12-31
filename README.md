# soundscape-sh

Pure-Python procedural ambient soundscape synthesizer. Generates seamless **stereo `.wav` focus audio** purely from math with **no MP3 samples, no APIs, and no `pip` dependencies**.

## Available Layers
| Layer | Synthesis Technique |
| :--- | :--- |
| `rain` | Voss-McCartney pink noise + low-pass filtering + randomized raindrop ping envelopes |
| `coffee` | Warm modulated murmur + sparse ceramic clink transients |
| `drone` | Detuned harmonic analog triad (`55 / 82.4 / 110.3 / 164.8 Hz`) with slow LFO |
| `binaural` | Stereo carrier offset (`--carrier` / `--beat`, e.g. 6 Hz Theta, 10 Hz Alpha, 40 Hz Gamma) |
| `vinyl` | Brown noise floor + stochastic dust crackles |
| `server` | Airflow hiss + subtle `60 / 120 Hz` hum |

## Built-In Presets
- `deep-work` - `rain:0.55,vinyl:0.25,binaural:0.20`
- `rainy-cafe` - `rain:0.50,coffee:0.55,vinyl:0.15`
- `night-coding` - `drone:0.45,rain:0.35,vinyl:0.20`
- `cosmic-sleep` - `drone:0.65,binaural:0.18`
- `gamma-sprint` - `server:0.35,binaural:0.30,rain:0.25`

## Usage
```bash
# List presets & layers
python3 soundscape.py --list

# Generate a 60-second rainy café mix
python3 soundscape.py --mix rainy-cafe --duration 60 --out cafe.wav

# Custom mix with 40 Hz Gamma binaural beats
python3 soundscape.py --mix "drone:0.5,rain:0.35,binaural:0.25" --beat 40 --duration 120 --seed 99 --out focus.wav
```

## Run Tests
```bash
python3 -m unittest test_soundscape.py -v
```

## License
MIT © Zahid Hussain
