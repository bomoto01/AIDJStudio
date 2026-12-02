# M6 — Beat & MIDI Generation Engine

## 1. Real MIDI File Generation (`mido`)
- `generate_midi_and_audio()` in `backend/app/services/audio_engine.py` generates standard `.mid` files (`MThd` header, `ticks_per_beat=480`) with `time_signature` and `set_tempo` meta messages.
- Supports patterns: `drum_pattern`, `bassline`, `melody`, `chord_progression`, `arpeggio`, `full_beat`.
- Drum & percussion layers: `kick` (36), `snare` (38), `clap` (39), `hihat` (42), `open_hihat` (46), `perc` (56).

## 2. Reproducibility & Musical Controls
- `seed`: deterministic NumPy RNG seed for reproducible phrasing & velocity humanization; stored in `SampleAsset.midi_data`.
- `swing`: `0.0` to `0.5` offbeat groove shift.
- `velocity`: `20` to `127` base MIDI velocity.
- `quantize`: `1/4`, `1/8`, `1/16`.
- `time_signature`: `4/4`, `3/4`, `6/8`.
- `POST /api/generator/generate` returns signed `stream_url` (WAV) and `midi_url` (`.mid`).
