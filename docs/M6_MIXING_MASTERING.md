# M6 — Mixing & Mastering Engine

## 1. Mastering Presets (`MASTERING_PRESETS`)
- `streaming` (`-14.0 LUFS`, `-1.0 dBTP` ceiling)
- `club` (`-8.5 LUFS`, `-0.3 dBTP` ceiling)
- `dj_mix` (`-10.5 LUFS`, `-0.5 dBTP` ceiling)
- `hq_wav` (`-11.0 LUFS`, `-0.5 dBTP` ceiling)
- Plus existing presets (`club_loud`, `streaming_balanced`, `vinahouse_punch`, `warm_analog`).

## 2. Real DSP & Metering
- FFmpeg 3-band EQ (`90 Hz`, `1 kHz`, `9 kHz`), `loudnorm` / `alimiter`, and `bypass_mastering` toggle for A/B comparison.
- `measure_audio_levels()` computes real `peak_dbfs`, `rms_dbfs`, `approx_lufs`, and `clipping_detected` (`peak >= 0.995`) on exported outputs.
