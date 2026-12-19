"""Real AI Audio Engine powered by Librosa, SciPy, SoundFile, Mido, and FFmpeg."""

from __future__ import annotations

import math
from pathlib import Path
import subprocess
from typing import Any

import librosa
import mido
import numpy as np
from scipy import signal
import soundfile as sf

from app.services.music_theory import build_harmonic_progression, export_musicxml_score

ALLOWED_FORMATS = {"mp3", "wav", "flac"}

KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl-Schmuckler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

NOTE_TO_MIDI = {
    "C": 60, "C#": 61, "Db": 61, "D": 62, "D#": 63, "Eb": 63,
    "E": 64, "F": 65, "F#": 66, "Gb": 66, "G": 67, "G#": 68,
    "Ab": 68, "A": 69, "A#": 70, "Bb": 70, "B": 71,
}

GENRE_PRESETS: dict[str, dict[str, Any]] = {
    "vinahouse": {"bpm": 140.0, "kick_freq": 54.0, "bass_pattern": "offbeat", "lead_wave": "saw", "sidechain": 0.65},
    "vinahouse_dap": {"bpm": 140.0, "kick_freq": 49.0, "bass_pattern": "offbeat", "lead_wave": "supersaw", "sidechain": 0.78},
    "haiyang_vinahouse": {"bpm": 136.0, "kick_freq": 50.0, "bass_pattern": "offbeat", "lead_wave": "pluck", "sidechain": 0.72},
    "viet_remix": {"bpm": 134.0, "kick_freq": 56.0, "bass_pattern": "offbeat", "lead_wave": "pluck", "sidechain": 0.55},
    "edm": {"bpm": 128.0, "kick_freq": 52.0, "bass_pattern": "driving", "lead_wave": "supersaw", "sidechain": 0.7},
    "house": {"bpm": 124.0, "kick_freq": 55.0, "bass_pattern": "groove", "lead_wave": "chord", "sidechain": 0.45},
    "deep_house": {"bpm": 122.0, "kick_freq": 50.0, "bass_pattern": "sub", "lead_wave": "pad", "sidechain": 0.4},
    "tech_house": {"bpm": 127.0, "kick_freq": 53.0, "bass_pattern": "rolling", "lead_wave": "pluck", "sidechain": 0.5},
    "progressive_house": {"bpm": 128.0, "kick_freq": 52.0, "bass_pattern": "driving", "lead_wave": "supersaw", "sidechain": 0.55},
    "techno": {"bpm": 136.0, "kick_freq": 49.0, "bass_pattern": "rumble", "lead_wave": "acid", "sidechain": 0.6},
    "trance": {"bpm": 138.0, "kick_freq": 52.0, "bass_pattern": "rolling", "lead_wave": "supersaw", "sidechain": 0.65},
    "future_bass": {"bpm": 150.0, "kick_freq": 50.0, "bass_pattern": "sub", "lead_wave": "supersaw", "sidechain": 0.75},
}


def validate_audio_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_FORMATS:
        raise ValueError(f"Định dạng không hỗ trợ: .{ext}. Chỉ hỗ trợ MP3, WAV, FLAC.")
    return ext


def validate_audio_magic_bytes(data: bytes, ext: str) -> None:
    """Verify file header magic bytes match declared audio format."""
    if len(data) < 12:
        raise ValueError("File âm thanh quá nhỏ hoặc bị hỏng.")
    if ext == "wav":
        if not (data[:4] == b"RIFF" and data[8:12] == b"WAVE"):
            raise ValueError("Header file không phải WAV hợp lệ (thiếu RIFF/WAVE).")
    elif ext == "flac":
        if data[:4] != b"fLaC":
            raise ValueError("Header file không phải FLAC hợp lệ (thiếu fLaC).")
    elif ext == "mp3":
        is_id3 = data[:3] == b"ID3"
        is_frame = data[0] == 0xFF and (data[1] & 0xE0) == 0xE0
        if not (is_id3 or is_frame):
            raise ValueError("Header file không phải MP3 hợp lệ.")


def extract_metadata_and_waveform(file_path: Path, num_peaks: int = 160) -> dict[str, Any]:
    """Read real audio file metadata and compute downsampled waveform peaks."""
    info = sf.info(str(file_path))
    duration = float(info.duration)
    sample_rate = int(info.samplerate)
    channels = int(info.channels)

    y, _ = librosa.load(str(file_path), sr=22050, mono=True, duration=min(duration, 300.0))
    if len(y) == 0:
        raise ValueError("File âm thanh rỗng hoặc không đọc được dữ liệu sóng.")

    peaks: list[float] = []
    chunk = max(1, len(y) // num_peaks)
    for i in range(0, len(y), chunk):
        seg = y[i : i + chunk]
        peaks.append(round(float(np.max(np.abs(seg))), 4))
    peaks = peaks[:num_peaks]

    return {
        "duration_seconds": round(duration, 3),
        "sample_rate": sample_rate,
        "channels": channels,
        "waveform_peaks": peaks,
    }


def _estimate_key(y: np.ndarray, sr: int) -> tuple[str, str, float]:
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = np.mean(chroma, axis=1)
    if float(np.std(chroma_mean)) < 1e-6:
        return "Unknown", "unknown", 0.0
    best_score = -1e9
    best_key = "Unknown"
    best_scale = "unknown"

    for i in range(12):
        maj_rot = np.roll(MAJOR_PROFILE, i)
        min_rot = np.roll(MINOR_PROFILE, i)
        maj_corr = float(np.corrcoef(chroma_mean, maj_rot)[0, 1])
        min_corr = float(np.corrcoef(chroma_mean, min_rot)[0, 1])
        if not math.isnan(maj_corr) and maj_corr > best_score:
            best_score = maj_corr
            best_key = KEY_NAMES[i]
            best_scale = "major"
        if not math.isnan(min_corr) and min_corr > best_score:
            best_score = min_corr
            best_key = f"{KEY_NAMES[i]}m"
            best_scale = "minor"

    if best_score < 0.20:
        return "Unknown", "unknown", round(max(0.0, best_score), 3)
    return best_key, best_scale, round(min(1.0, max(0.0, best_score)), 3)


def extract_zoomed_waveform(file_path: Path, zoom: int = 1) -> list[float]:
    """Return downsampled waveform peaks at requested zoom level (1x=160, 2x=320, 4x=640, max 1024)."""
    num_peaks = min(1024, max(80, 160 * max(1, min(6, zoom))))
    meta = extract_metadata_and_waveform(file_path, num_peaks=num_peaks)
    return meta["waveform_peaks"]


def _estimate_chords(y: np.ndarray, sr: int, beat_times: list[float]) -> list[dict[str, Any]]:
    if len(beat_times) < 4:
        return []
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr)
    chords: list[dict[str, Any]] = []

    step = 4  # 1 bar (4 beats)
    for idx in range(0, len(beat_times) - 1, step):
        t0 = beat_times[idx]
        t1 = beat_times[min(idx + step, len(beat_times) - 1)]
        mask = (times >= t0) & (times < t1)
        if not np.any(mask):
            continue
        vec = np.mean(chroma[:, mask], axis=1)
        root_idx = int(np.argmax(vec))
        third_maj = vec[(root_idx + 4) % 12]
        third_min = vec[(root_idx + 3) % 12]
        chord_name = KEY_NAMES[root_idx] if third_maj >= third_min else f"{KEY_NAMES[root_idx]}m"
        chords.append({"time": round(t0, 2), "duration": round(t1 - t0, 2), "chord": chord_name})
    return chords[:64]


def _detect_structure(y: np.ndarray, sr: int, duration: float) -> list[dict[str, Any]]:
    """Detect song structure segments from RMS energy & spectral contrast."""
    hop = 512
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    if len(rms) == 0 or duration <= 0:
        return []

    rms_norm = rms / (np.max(rms) + 1e-8)
    num_windows = max(4, min(8, int(duration // 12) or 4))
    win_dur = duration / num_windows

    segments: list[dict[str, Any]] = []
    for i in range(num_windows):
        t0 = round(i * win_dur, 2)
        t1 = round(min(duration, (i + 1) * win_dur), 2)
        mask = (times >= t0) & (times < t1)
        e = float(np.mean(rms_norm[mask])) if np.any(mask) else 0.5

        if i == 0:
            label = "Intro"
        elif i == num_windows - 1:
            label = "Outro"
        elif e >= 0.72:
            label = "Drop"
        elif e >= 0.55:
            label = "Chorus"
        elif i > 1 and e < 0.35:
            label = "Bridge"
        elif i % 2 == 1 and e < 0.6:
            label = "Pre-Chorus"
        else:
            label = "Verse"

        segments.append({
            "label": label,
            "start_time": t0,
            "end_time": t1,
            "energy_level": round(min(1.0, max(0.0, e)), 3),
            "confidence": round(0.75 + 0.2 * min(1.0, e), 3),
            "sort_order": i,
        })
    return segments


def analyze_audio_file(file_path: Path) -> dict[str, Any]:
    """Perform full DSP/MIR analysis on a real audio file."""
    info = sf.info(str(file_path))
    bit_depth = 16 if "16" in (info.subtype_info or "") else (24 if "24" in (info.subtype_info or "") else None)

    y, sr = librosa.load(str(file_path), sr=22050, mono=True, duration=180.0)
    if len(y) == 0:
        raise ValueError("Không thể phân tích file âm thanh rỗng.")

    duration = float(librosa.get_duration(y=y, sr=sr))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    bpm_val = float(np.asarray(tempo).item()) if np.ndim(tempo) > 0 else float(tempo)
    if bpm_val <= 0 or math.isnan(bpm_val):
        bpm_val = 0.0
    else:
        bpm_val = round(bpm_val, 2)

    beat_times = [round(float(t), 3) for t in librosa.frames_to_time(beat_frames, sr=sr)]
    downbeats = beat_times[::4]
    bars = [{"bar": idx + 1, "time": t} for idx, t in enumerate(downbeats)]
    phrases = [{"phrase": idx + 1, "time": t} for idx, t in enumerate(downbeats[::4])]

    # Tempo stability & BPM confidence
    if len(beat_times) >= 4 and bpm_val > 0:
        ibis = np.diff(beat_times)
        cv = float(np.std(ibis) / (np.mean(ibis) + 1e-6))
        tempo_stability = round(max(0.0, min(1.0, 1.0 - cv)), 3)
        bpm_confidence = tempo_stability
    else:
        tempo_stability = 0.0
        bpm_confidence = 0.0

    musical_key, scale, key_confidence = _estimate_key(y, sr)

    rms = librosa.feature.rms(y=y)[0]
    rms_mean = float(np.mean(rms))
    energy = round(min(1.0, max(0.05, rms_mean * 3.5)), 3)

    # Energy curve (64 points) & silence detection
    e_chunk = max(1, len(rms) // 64)
    rms_max = float(np.max(rms)) + 1e-8
    energy_curve = [round(float(np.mean(rms[i : i + e_chunk]) / rms_max), 3) for i in range(0, len(rms), e_chunk)][:64]
    non_silent = librosa.effects.split(y, top_db=35)
    silence_sections: list[dict[str, float]] = []
    prev_end = 0.0
    for s_idx, e_idx in non_silent:
        st = round(float(s_idx / sr), 2)
        if st - prev_end >= 0.4:
            silence_sections.append({"start_time": prev_end, "end_time": st})
        prev_end = round(float(e_idx / sr), 2)

    peak_amp = float(np.max(np.abs(y)))
    peak_db = round(20.0 * math.log10(max(peak_amp, 1e-7)), 2)
    loudness_lufs = round(20.0 * math.log10(max(rms_mean, 1e-7)) - 0.691, 2)

    # Vocal presence heuristic: ratio of mid-band (300Hz-3400Hz) energy
    spec = np.abs(librosa.stft(y))
    freqs = librosa.fft_frequencies(sr=sr)
    vocal_mask = (freqs >= 300) & (freqs <= 3400)
    vocal_ratio = float(np.sum(spec[vocal_mask, :]) / (np.sum(spec) + 1e-8))
    vocal_presence = round(min(1.0, max(0.0, vocal_ratio * 1.4)), 3)

    if energy > 0.72 and bpm_val >= 128:
        mood = "Energetic / Club"
    elif energy > 0.55:
        mood = "Uplifting / Groove"
    elif scale == "minor":
        mood = "Melancholic / Deep"
    else:
        mood = "Chill / Warm"

    chords = _estimate_chords(y, sr, beat_times)
    segments = _detect_structure(y, sr, duration)

    return {
        "bpm": bpm_val,
        "bpm_confidence": bpm_confidence,
        "musical_key": musical_key,
        "key_confidence": key_confidence,
        "scale": scale,
        "energy": energy,
        "mood": mood,
        "vocal_presence": vocal_presence,
        "tempo_stability": tempo_stability,
        "chords": chords,
        "loudness_lufs": loudness_lufs,
        "peak_db": peak_db,
        "analysis_meta": {
            "auto_bpm": bpm_val,
            "auto_key": musical_key,
            "bit_depth": bit_depth,
            "energy_curve": energy_curve,
            "silence_sections": silence_sections,
            "structure_source": "rms_energy_heuristic",
        },
        "beat_map": {
            "beats": beat_times,
            "downbeats": downbeats,
            "bars": bars,
            "phrases": phrases,
        },
        "segments": segments,
    }


def _parse_key_root(musical_key: str) -> tuple[int, bool]:
    clean = musical_key.strip()
    is_minor = clean.endswith("m")
    root = clean[:-1] if is_minor else clean
    midi_root = NOTE_TO_MIDI.get(root, 69)  # default A4=69
    return midi_root, is_minor


def generate_midi_and_audio(
    out_wav: Path,
    out_mid: Path,
    gen_type: str,
    genre: str,
    bpm: float,
    musical_key: str,
    bars: int = 4,
    render_audio: bool = True,
    seed: int | None = None,
    swing: float = 0.0,
    velocity: int = 105,
    quantize: str = "1/16",
    time_signature: str = "4/4",
    include_percussion: bool = True,
) -> dict[str, Any]:
    """Generate real reproducible MIDI file and optionally synthesize real WAV audio."""
    sr = 44100
    ts_parts = time_signature.split("/")
    ts_num = int(ts_parts[0]) if len(ts_parts) == 2 and ts_parts[0].isdigit() else 4
    ts_den = int(ts_parts[1]) if len(ts_parts) == 2 and ts_parts[1].isdigit() else 4
    beats_per_bar = ts_num if ts_den == 4 else max(2, int(ts_num * 4 / ts_den))
    total_beats = bars * beats_per_bar
    sec_per_beat = 60.0 / bpm
    total_sec = total_beats * sec_per_beat
    preset = GENRE_PRESETS.get(genre, GENRE_PRESETS["vinahouse"])
    root_midi, is_minor = _parse_key_root(musical_key)
    scale_intervals = [0, 2, 3, 5, 7, 8, 10] if is_minor else [0, 2, 4, 5, 7, 9, 11]

    seed_used = int(seed) if seed is not None else 42
    rng = np.random.default_rng(seed_used)
    base_vel = max(20, min(127, int(velocity)))
    q_step = {"1/4": 1.0, "1/8": 0.5, "1/16": 0.25}.get(quantize, 0.25)

    def _quantize_and_swing(beat_pos: float) -> float:
        q = round(beat_pos / q_step) * q_step
        frac = q - int(q)
        if swing > 0.0 and abs(frac - 0.5) < 0.01:
            q += swing * 0.25
        return max(0.0, min(float(total_beats) - 0.05, q))

    def _vel(scale_factor: float = 1.0) -> int:
        jitter = int(rng.integers(-6, 7)) if seed is not None else 0
        return max(20, min(127, int(base_vel * scale_factor) + jitter))

    # Build real MIDI file
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("time_signature", numerator=ts_num, denominator=ts_den, time=0))
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))

    midi_events: list[dict[str, Any]] = []
    if gen_type == "drum_pattern":
        for b in range(total_beats):
            midi_events.append({"beat": float(b), "note": 36, "vel": _vel(1.05), "dur": 0.25, "role": "kick"})
            if b % 2 == 1:
                midi_events.append({"beat": float(b), "note": 38, "vel": _vel(0.95), "dur": 0.25, "role": "snare"})
                if include_percussion:
                    midi_events.append({"beat": float(b), "note": 39, "vel": _vel(0.9), "dur": 0.2, "role": "clap"})
            midi_events.append({"beat": _quantize_and_swing(b + 0.5), "note": 42, "vel": _vel(0.78), "dur": 0.2, "role": "hihat"})
            if include_percussion and b % beats_per_bar == beats_per_bar - 1:
                midi_events.append({"beat": _quantize_and_swing(b + 0.5), "note": 46, "vel": _vel(0.85), "dur": 0.35, "role": "open_hihat"})
                midi_events.append({"beat": _quantize_and_swing(b + 0.75), "note": 56, "vel": _vel(0.72), "dur": 0.2, "role": "perc"})
    elif gen_type == "bassline":
        for b in range(total_beats):
            deg_idx = (b // beats_per_bar + int(rng.integers(0, 2) if seed is not None else 0)) % len(scale_intervals)
            note = root_midi - 24 + scale_intervals[deg_idx]
            pos = _quantize_and_swing(b + 0.5 if preset["bass_pattern"] == "offbeat" else float(b))
            midi_events.append({"beat": pos, "note": note, "vel": _vel(1.0), "dur": 0.4, "role": "bass"})
    elif gen_type in ("chord_progression", "arpeggio"):
        prog = [0, 5, 3, 4]
        for bar_i in range(bars):
            deg = prog[bar_i % len(prog)]
            chord_notes = [root_midi + scale_intervals[(deg + k) % 7] for k in (0, 2, 4)]
            if gen_type == "chord_progression":
                for cn in chord_notes:
                    midi_events.append({"beat": float(bar_i * beats_per_bar), "note": cn, "vel": _vel(0.82), "dur": float(beats_per_bar - 0.5), "role": "chord"})
            else:
                steps = beats_per_bar * 2
                for step in range(steps):
                    cn = chord_notes[step % len(chord_notes)]
                    midi_events.append({"beat": _quantize_and_swing(bar_i * beats_per_bar + step * 0.5), "note": cn, "vel": _vel(0.9), "dur": 0.4, "role": "arp"})
    else:  # melody or full_beat
        mel_pattern = [0, 2, 4, 3, 2, 1, 0, 4]
        if seed is not None and seed_used != 42:
            rng.shuffle(mel_pattern)
        for b in range(total_beats):
            if gen_type == "full_beat":
                midi_events.append({"beat": float(b), "note": 36, "vel": _vel(1.05), "dur": 0.25, "role": "kick"})
                if b % 2 == 1 and include_percussion:
                    midi_events.append({"beat": float(b), "note": 39, "vel": _vel(0.88), "dur": 0.2, "role": "clap"})
                midi_events.append({"beat": _quantize_and_swing(b + 0.5), "note": 42, "vel": _vel(0.76), "dur": 0.2, "role": "hihat"})
                if include_percussion and b % beats_per_bar == beats_per_bar - 1:
                    midi_events.append({"beat": _quantize_and_swing(b + 0.5), "note": 46, "vel": _vel(0.82), "dur": 0.35, "role": "open_hihat"})
                bass_note = root_midi - 24 + (0 if b % (beats_per_bar * 2) < beats_per_bar else scale_intervals[5])
                midi_events.append({"beat": _quantize_and_swing(b + 0.5), "note": bass_note, "vel": _vel(0.98), "dur": 0.4, "role": "bass"})
            m_note = root_midi + scale_intervals[mel_pattern[b % len(mel_pattern)] % len(scale_intervals)]
            midi_events.append({"beat": float(b), "note": m_note, "vel": _vel(0.92), "dur": 0.45, "role": "lead"})

    # Convert events to delta-tick MIDI messages
    raw_msgs: list[tuple[int, mido.Message]] = []
    for ev in midi_events:
        on_tick = int(ev["beat"] * 480)
        off_tick = int((ev["beat"] + ev["dur"]) * 480)
        ch = 9 if ev["role"] in ("kick", "snare", "hihat", "open_hihat", "clap", "perc") else 0
        raw_msgs.append((on_tick, mido.Message("note_on", note=int(ev["note"]), velocity=int(ev["vel"]), channel=ch)))
        raw_msgs.append((off_tick, mido.Message("note_off", note=int(ev["note"]), velocity=0, channel=ch)))
    raw_msgs.sort(key=lambda x: x[0])

    prev_tick = 0
    for tick, msg in raw_msgs:
        delta = max(0, tick - prev_tick)
        track.append(msg.copy(time=delta))
        prev_tick = tick
    out_mid.parent.mkdir(parents=True, exist_ok=True)
    mid.save(str(out_mid))

    audio_size = 0
    if render_audio:
        n_samples = int(total_sec * sr)
        buf = np.zeros((n_samples, 2), dtype=np.float32)

        for ev in midi_events:
            start_idx = int(ev["beat"] * sec_per_beat * sr)
            if start_idx >= n_samples:
                continue
            dur_s = ev["dur"] * sec_per_beat
            len_s = min(int(dur_s * sr), n_samples - start_idx)
            if len_s <= 0:
                continue
            t = np.linspace(0, len_s / sr, len_s, endpoint=False)
            role = ev["role"]
            vel_gain = float(ev["vel"]) / 115.0

            if role == "kick":
                freq_env = preset["kick_freq"] + 110.0 * np.exp(-t * 38.0)
                phase = 2.0 * np.pi * np.cumsum(freq_env) / sr
                sig = np.sin(phase) * np.exp(-t * 11.0) * 0.85 * vel_gain
            elif role == "snare":
                noise = np.random.default_rng(42).uniform(-1, 1, len_s)
                tone = np.sin(2 * np.pi * 185.0 * t) * np.exp(-t * 22.0)
                sig = (noise * 0.45 * np.exp(-t * 16.0) + tone * 0.4) * vel_gain
            elif role == "clap":
                noise = np.random.default_rng(99).uniform(-1, 1, len_s)
                burst = np.exp(-t * 28.0) + 0.5 * np.exp(-np.maximum(0.0, t - 0.015) * 32.0)
                sig = noise * 0.42 * burst * vel_gain
            elif role == "hihat":
                noise = np.random.default_rng(7).uniform(-1, 1, len_s)
                sig = noise * 0.22 * np.exp(-t * 40.0) * vel_gain
            elif role == "open_hihat":
                noise = np.random.default_rng(17).uniform(-1, 1, len_s)
                sig = noise * 0.26 * np.exp(-t * 9.0) * vel_gain
            elif role == "perc":
                sig = np.sin(2 * np.pi * 540.0 * t) * np.exp(-t * 24.0) * 0.35 * vel_gain
            elif role == "bass":
                freq = 440.0 * (2.0 ** ((ev["note"] - 69) / 12.0))
                sig = _synth_punchy_bass(t, freq, sr, style="vinahouse_offbeat", drive=2.2, sub_level=0.85) * vel_gain
            else:
                freq = 440.0 * (2.0 ** ((ev["note"] - 69) / 12.0))
                saw1 = 2.0 * (t * freq - np.floor(0.5 + t * freq))
                saw2 = 2.0 * (t * (freq * 1.004) - np.floor(0.5 + t * (freq * 1.004)))
                env = np.minimum(1.0, t / 0.015) * np.exp(-t * 4.5)
                sig = 0.25 * (saw1 + saw2) * env * vel_gain

            buf[start_idx : start_idx + len_s, 0] += sig
            buf[start_idx : start_idx + len_s, 1] += sig

        peak = float(np.max(np.abs(buf)))
        if peak > 0.95:
            buf = buf / peak * 0.92

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_wav), buf, sr, subtype="PCM_16")
        audio_size = out_wav.stat().st_size

    return {
        "midi_notes": len(midi_events),
        "duration_seconds": round(total_sec, 3),
        "audio_size_bytes": audio_size,
        "midi_size_bytes": out_mid.stat().st_size,
        "seed_used": seed_used,
        "swing": swing,
        "velocity": base_vel,
        "quantize": quantize,
        "time_signature": time_signature,
        "events": midi_events[:128],
    }


def _synth_punchy_bass(
    t: np.ndarray,
    freq: float,
    sr: int,
    style: str = "vinahouse_offbeat",
    drive: float = 2.2,
    sub_level: float = 0.85,
) -> np.ndarray:
    """Synthesize tight, punchy, saturated club bass (808 Sub / Square Sub / Vinahouse / Rolling)."""
    # 1. Sub sine core with pitch-drop punch transient in first ~25ms
    pitch_boost = 2.2 if style == "808_sub" else 1.8
    freq_env = freq + freq * pitch_boost * np.exp(-t * 55.0)
    phase = 2.0 * np.pi * np.cumsum(freq_env) / sr
    sub_sine = np.sin(phase) * sub_level

    # 2. Harmonic grit layer (square for square_sub/808, sawtooth for vinahouse/rolling)
    raw_saw = 2.0 * (t * freq - np.floor(0.5 + t * freq))
    raw_sq = np.sign(np.sin(2.0 * np.pi * freq * t))
    harm = (0.65 * raw_sq + 0.35 * raw_saw) if style in ("square_sub", "808_sub") else (0.7 * raw_saw + 0.3 * raw_sq)

    # Low-pass filter harmonic layer so bass stays tight & clean without mud
    cutoff = 380.0 if style == "808_sub" else 460.0
    if len(harm) > 32:
        sos = signal.butter(4, min(cutoff, sr * 0.45), btype="lowpass", fs=sr, output="sos")
        harm = signal.sosfilt(sos, harm)

    # 3. Amplitude envelope tailored per bass style
    decay = 3.2 if style == "808_sub" else (6.5 if style == "vinahouse_offbeat" else 7.8)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * decay)
    raw_mix = (sub_sine + 0.48 * harm) * env

    # 4. Soft-clip analog saturation for fat perceived loudness
    d = max(1.0, min(4.5, float(drive)))
    sat = np.tanh(d * raw_mix) / np.tanh(d)
    return (sat * 0.88).astype(np.float32)


def generate_punchy_bass_clip(
    out_wav: Path,
    out_mid: Path,
    bpm: float = 140.0,
    musical_key: str = "Am",
    bars: int = 4,
    bass_style: str = "vinahouse_offbeat",
    drive: float = 2.4,
    sub_level: float = 0.88,
    seed: int = 2026,
) -> dict[str, Any]:
    """AI Punchy Bass Generator: creates real saturated heavy bass WAV + MIDI + clip positions."""
    sr = 44100
    sec_per_beat = 60.0 / bpm
    total_beats = bars * 4
    total_sec = total_beats * sec_per_beat
    root_midi, is_minor = _parse_key_root(musical_key)
    scale = [0, 2, 3, 5, 7, 8, 10] if is_minor else [0, 2, 4, 5, 7, 9, 11]
    prog = [0, 5, 2, 6] if is_minor else [0, 4, 5, 3]  # i-VI-III-VII / I-V-vi-IV
    rng = np.random.default_rng(seed)

    events: list[dict[str, Any]] = []
    for bar_i in range(bars):
        deg = prog[bar_i % len(prog)]
        base_note = root_midi - 24 + scale[deg]
        if bass_style == "808_sub":
            # Heavy trap/festival 808 hits with octave glide accents
            hits = [(0.0, 1.4, base_note), (1.5, 0.9, base_note), (2.75, 0.95, base_note + (12 if bar_i % 2 else 0))]
        elif bass_style == "square_sub":
            hits = [(0.0, 0.9, base_note), (1.0, 0.9, base_note), (2.0, 0.9, base_note), (3.0, 0.9, base_note + 7 if bar_i % 2 else base_note)]
        elif bass_style == "rolling_bass":
            hits = [(b + off, 0.22, base_note) for b in range(4) for off in (0.25, 0.5, 0.75)]
        else:  # vinahouse_offbeat
            hits = [(b + 0.5, 0.44, base_note + (12 if (bar_i % 2 == 1 and b == 3) else 0)) for b in range(4)]

        for beat_off, dur_b, note_num in hits:
            vel = int(min(127, max(95, 118 + rng.integers(-6, 7))))
            events.append({"beat": round(bar_i * 4 + beat_off, 3), "note": int(note_num), "vel": vel, "dur": dur_b, "role": "bass"})

    # Save real MIDI
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    raw_msgs: list[tuple[int, mido.Message]] = []
    for ev in events:
        on_tick = int(ev["beat"] * 480)
        off_tick = int((ev["beat"] + ev["dur"]) * 480)
        raw_msgs.append((on_tick, mido.Message("note_on", note=ev["note"], velocity=ev["vel"], channel=0)))
        raw_msgs.append((off_tick, mido.Message("note_off", note=ev["note"], velocity=0, channel=0)))
    raw_msgs.sort(key=lambda x: x[0])
    prev = 0
    for tick, msg in raw_msgs:
        track.append(msg.copy(time=max(0, tick - prev)))
        prev = tick
    out_mid.parent.mkdir(parents=True, exist_ok=True)
    mid.save(str(out_mid))

    # Render real punchy heavy bass WAV
    n_samples = int(total_sec * sr)
    buf = np.zeros((n_samples, 2), dtype=np.float32)
    for ev in events:
        s_idx = int(ev["beat"] * sec_per_beat * sr)
        if s_idx >= n_samples:
            continue
        length = min(int(ev["dur"] * sec_per_beat * sr), n_samples - s_idx)
        if length <= 0:
            continue
        t = np.linspace(0, length / sr, length, endpoint=False)
        freq = 440.0 * (2.0 ** ((ev["note"] - 69) / 12.0))
        sig = _synth_punchy_bass(t, freq, sr, style=bass_style, drive=drive, sub_level=sub_level) * (ev["vel"] / 120.0)
        buf[s_idx : s_idx + length, 0] += sig
        buf[s_idx : s_idx + length, 1] += sig

    # Sidechain pump envelope on every beat so bass hugs the kick tightly
    samples_per_beat = max(1, int(sec_per_beat * sr))
    beat_phase = (np.arange(n_samples) % samples_per_beat) / float(samples_per_beat)
    sidechain = (1.0 - 0.45 * np.exp(-beat_phase * 8.5)).astype(np.float32)
    buf[:, 0] *= sidechain
    buf[:, 1] *= sidechain

    peak = float(np.max(np.abs(buf)))
    if peak > 0.96:
        buf = buf / peak * 0.92
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), buf, sr, subtype="PCM_16")
    return {
        "midi_notes": len(events),
        "duration_seconds": round(total_sec, 3),
        "audio_size_bytes": out_wav.stat().st_size,
        "midi_size_bytes": out_mid.stat().st_size,
        "bass_style": bass_style,
        "drive": drive,
        "sub_level": sub_level,
        "events": events[:128],
    }


def _apply_tempo_delay_reverb(bus: np.ndarray, sr: int, sec_per_beat: float) -> np.ndarray:
    """Add tempo-synced stereo ping-pong delay (3/4 & 1/2 beat) + warm multi-tap room reverb."""
    n = len(bus)
    out = bus.copy()
    d_left = int(0.75 * sec_per_beat * sr)
    d_right = int(0.5 * sec_per_beat * sr)
    if 0 < d_left < n:
        out[d_left:, 0] += bus[: n - d_left, 1] * 0.24
    if 0 < d_right < n:
        out[d_right:, 1] += bus[: n - d_right, 0] * 0.26
    for tap_ms, gain in ((23, 0.14), (41, 0.11), (67, 0.08), (97, 0.05)):
        tap = int(tap_ms * sr / 1000)
        if 0 < tap < n:
            out[tap:, 0] += bus[: n - tap, 0] * gain
            out[tap:, 1] += bus[: n - tap, 1] * gain
    return out


def _apply_vocal_chop_stutter(vocal_sig: np.ndarray, sr: int, sec_per_beat: float) -> np.ndarray:
    """Create rhythmic 1/8 & 1/16 beat vocal chop stutters ('giật giật') from energetic slices."""
    n = len(vocal_sig)
    out = vocal_sig.copy()
    slice_len = max(1, int(0.25 * sec_per_beat * sr))
    step_len = max(1, int(sec_per_beat * sr))
    # Find loudest 1/16th slice as signature chop motif
    best_idx = 0
    best_rms = 0.0
    for idx in range(0, max(1, n - slice_len), slice_len):
        r = float(np.sqrt(np.mean(np.square(vocal_sig[idx : idx + slice_len]))))
        if r > best_rms:
            best_rms = r
            best_idx = idx
    if best_rms <= 1e-4:
        return out

    chop = vocal_sig[best_idx : best_idx + slice_len].copy()
    fade = min(len(chop) // 6, int(0.008 * sr))
    if fade > 0:
        chop[:fade] *= np.linspace(0.0, 1.0, fade)
        chop[-fade:] *= np.linspace(1.0, 0.0, fade)

    # Overlay rhythmic stutter chops on beat 4 of every 2 bars
    for b_idx in range(3, n // step_len, 4):
        pos = b_idx * step_len
        for rep in range(3):
            p = pos + rep * slice_len
            end = min(n, p + len(chop))
            if p < n and end > p:
                out[p:end] = out[p:end] * 0.35 + chop[: end - p] * 0.85
    return out


def _synth_triple_osc_supersaw(t: np.ndarray, freq: float, detune_ratio: float = 0.006) -> tuple[np.ndarray, np.ndarray]:
    """LMMS TripleOscillator-inspired stereo detuned supersaw + sub-octave."""
    osc1 = 2.0 * (t * freq - np.floor(0.5 + t * freq))
    osc2 = 2.0 * (t * (freq * (1.0 - detune_ratio)) - np.floor(0.5 + t * (freq * (1.0 - detune_ratio))))
    osc3 = 2.0 * (t * (freq * (1.0 + detune_ratio)) - np.floor(0.5 + t * (freq * (1.0 + detune_ratio))))
    sub = np.sin(2.0 * np.pi * (freq * 0.5) * t) * 0.35
    left = 0.32 * (osc1 + 0.85 * osc2 + 0.5 * osc3) + sub
    right = 0.32 * (osc1 + 0.5 * osc2 + 0.85 * osc3) + sub
    return left, right


def _parse_chord_symbol(symbol: str) -> tuple[list[int], int]:
    """Convert a chord symbol like 'Gm', 'A#', 'Dm', 'F' into (triad_midi, bass_root_midi)."""
    s = (symbol or "").strip()
    if not s:
        return [60, 63, 67], 36
    is_minor = s.endswith("m") and not s.endswith("dim")
    root_name = s[:-1] if is_minor else s
    root_midi = NOTE_TO_MIDI.get(root_name, 60)
    third = 3 if is_minor else 4
    triad = [root_midi, root_midi + third, root_midi + 7]
    bass_root = root_midi - 24
    while bass_root > 39:
        bass_root -= 12
    while bass_root < 28:
        bass_root += 12
    return triad, bass_root


def _chords_from_analysis(
    detected_chords: list[dict[str, Any]] | None,
    total_bars: int,
    fallback_chords: list[list[int]],
    fallback_roots: list[int],
) -> tuple[list[list[int]], list[int]]:
    """Use real detected song chords per bar when available so bass/pluck never clash."""
    if not detected_chords:
        return fallback_chords, fallback_roots
    parsed = [_parse_chord_symbol(str(c.get("chord", ""))) for c in detected_chords if isinstance(c, dict) and c.get("chord")]
    if not parsed:
        return fallback_chords, fallback_roots
    bar_chords: list[list[int]] = []
    bass_roots: list[int] = []
    for i in range(total_bars):
        triad, root = parsed[i % len(parsed)]
        bar_chords.append(triad)
        bass_roots.append(root)
    return bar_chords, bass_roots


_SAMPLES_DIR = Path(__file__).resolve().parents[2] / "samples"
_SAMPLE_CACHE: dict[str, np.ndarray | None] = {}


def _load_drum_sample(name: str, sr: int = 44100) -> np.ndarray | None:
    """Load and cache a real studio one-shot WAV sample from backend/samples/."""
    if name in _SAMPLE_CACHE:
        return _SAMPLE_CACHE[name]
    path = _SAMPLES_DIR / f"{name}.wav"
    if not path.exists():
        _SAMPLE_CACHE[name] = None
        return None
    try:
        data, file_sr = sf.read(str(path), always_2d=True)
        data = data.astype(np.float32)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        if file_sr != sr:
            l = librosa.resample(data[:, 0], orig_sr=file_sr, target_sr=sr)
            r = librosa.resample(data[:, 1], orig_sr=file_sr, target_sr=sr)
            data = np.stack([l, r], axis=1).astype(np.float32)
        peak = float(np.max(np.abs(data)))
        if peak > 1e-4:
            data = data / peak * 0.95
        _SAMPLE_CACHE[name] = data
        return data
    except Exception:
        _SAMPLE_CACHE[name] = None
        return None


def _mix_sample(mix: np.ndarray, start_idx: int, sample: np.ndarray, gain: float, max_len: int | None = None) -> None:
    """Add a stereo one-shot sample into mix buffer at start_idx with gain & optional fade-out trim."""
    n = len(mix)
    if start_idx >= n or start_idx < 0:
        return
    s_len = len(sample)
    if max_len is not None:
        s_len = min(s_len, max_len)
    copy_len = min(s_len, n - start_idx)
    if copy_len <= 0:
        return
    seg = sample[:copy_len]
    if max_len is not None and copy_len == max_len and copy_len > 128:
        fade = min(copy_len // 5, 512)
        env = np.ones(copy_len, dtype=np.float32)
        env[-fade:] = np.linspace(1.0, 0.0, fade, dtype=np.float32)
        mix[start_idx : start_idx + copy_len] += seg * (gain * env[:, None])
    else:
        mix[start_idx : start_idx + copy_len] += seg * gain


def render_remix_audio(
    out_wav: Path,
    source_path: Path | None,
    source_bpm: float | None,
    genre: str,
    target_bpm: float,
    musical_key: str,
    energy: float,
    duration_seconds: float,
    vocal_mode: str,
    melody_mode: str,
    sections: list[dict[str, Any]],
    vocal_stem_path: Path | None = None,
    out_musicxml: Path | None = None,
    title: str = "AI DJ STUDIO Remix",
    source_offset_seconds: float = 0.0,
    detected_chords: list[dict[str, Any]] | None = None,
    beat_wav_path: Path | None = None,
    beat_bpm: float | None = None,
    beat_key: str | None = None,
) -> dict[str, Any]:
    """Render a real multi-section DJ Remix WAV using LMMS-inspired DSP & MuseScore harmony."""
    sr = 44100
    n_samples = int(duration_seconds * sr)
    mix = np.zeros((n_samples, 2), dtype=np.float32)
    synth_bus = np.zeros((n_samples, 2), dtype=np.float32)

    sec_per_beat = 60.0 / target_bpm
    preset = GENRE_PRESETS.get(genre, GENRE_PRESETS["vinahouse"])
    total_beats = max(4, int(duration_seconds / sec_per_beat))
    total_bars = max(1, (total_beats + 3) // 4)
    harmony = build_harmonic_progression(musical_key, genre, bars=total_bars)
    bar_chords, bass_roots = _chords_from_analysis(
        detected_chords,
        total_bars,
        harmony["bar_chords"],
        harmony["bass_roots"],
    )
    arp_notes = harmony["arp_notes"]
    melody_notes = harmony["melody_notes"]
    is_haiyang = genre == "haiyang_vinahouse"

    # Build beat-by-beat energy curve from arrangement sections
    section_map: list[tuple[int, int, str, float]] = []
    cur_bar = 1
    for sec in sections:
        bars = int(sec.get("bars", 8))
        start_b = (cur_bar - 1) * 4
        end_b = start_b + bars * 4
        section_map.append((start_b, end_b, str(sec.get("section_type", "Drop 1")), float(sec.get("energy", energy))))
        cur_bar += bars

    def get_section_at_beat(beat_idx: int) -> tuple[str, float, bool]:
        for s_b, e_b, s_type, s_e in section_map:
            if s_b <= beat_idx < e_b:
                return s_type, s_e, (beat_idx == s_b)
        return "Drop 1", energy, False

    rng = np.random.default_rng(2026)

    # Preload real studio TR-909 Detroit WAV one-shots (fallback to DSP if missing)
    smp_kick = _load_drum_sample("kick", sr)
    smp_kick_short = _load_drum_sample("kick_short", sr)
    smp_clap = _load_drum_sample("clap", sr)
    smp_open_hat = _load_drum_sample("open_hat", sr)
    smp_closed_hat = _load_drum_sample("hihat_closed", sr)
    smp_snare = _load_drum_sample("snare", sr)
    smp_crash = _load_drum_sample("crash", sr)
    smp_tom = _load_drum_sample("tom", sr)

    samples_per_beat = max(1, int(sec_per_beat * sr))
    beat_phase = (np.arange(n_samples) % samples_per_beat) / float(samples_per_beat)
    using_real_beat = beat_wav_path is not None and beat_wav_path.exists()

    if using_real_beat:
        y_beat, _ = librosa.load(str(beat_wav_path), sr=sr, mono=False, duration=duration_seconds + 8.0)
        if y_beat.ndim == 1:
            y_beat = np.stack([y_beat, y_beat], axis=0)
        # Pitch-shift beat gently (-5..+5 semitones) to match song key
        if beat_key and musical_key and beat_key != musical_key:
            try:
                src_r, _ = _parse_key_root(beat_key)
                tgt_r, _ = _parse_key_root(musical_key)
                diff = (tgt_r - src_r) % 12
                if diff > 6:
                    diff -= 12
                diff = max(-5, min(5, diff))
                if abs(diff) > 0:
                    y_beat = np.stack(
                        [
                            librosa.effects.pitch_shift(y_beat[0], sr=sr, n_steps=diff),
                            librosa.effects.pitch_shift(y_beat[1], sr=sr, n_steps=diff),
                        ],
                        axis=0,
                    )
            except Exception:
                pass
        # Time-stretch beat to target_bpm
        if beat_bpm and beat_bpm > 0 and abs(beat_bpm - target_bpm) > 1.0:
            rate = max(0.7, min(1.35, target_bpm / beat_bpm))
            y_beat = np.stack(
                [
                    librosa.effects.time_stretch(y_beat[0], rate=rate),
                    librosa.effects.time_stretch(y_beat[1], rate=rate),
                ],
                axis=0,
            )
        b_len = y_beat.shape[1]
        if b_len > 0:
            reps = (n_samples + b_len - 1) // b_len
            tiled = np.tile(y_beat, (1, reps))[:, :n_samples]
            mix[:, 0] += tiled[0].astype(np.float32) * 0.88
            mix[:, 1] += tiled[1].astype(np.float32) * 0.88
    else:
        for b in range(total_beats):
            s_type, sec_energy, is_sec_start = get_section_at_beat(b)
            start_idx = int(b * sec_per_beat * sr)
            if start_idx >= n_samples:
                break
            bar_idx = min(total_bars - 1, b // 4)
            is_drop_or_main = ("Drop" in s_type) or ("Main" in s_type)

            # 0. Drop Impact Crash on section entry (real TR-909 crash + clean sub-drop)
            if is_sec_start and is_drop_or_main:
                if smp_crash is not None:
                    _mix_sample(mix, start_idx, smp_crash, 0.34 * sec_energy)
                else:
                    imp_len = min(int(1.2 * sr), n_samples - start_idx)
                    it = np.linspace(0, imp_len / sr, imp_len, endpoint=False)
                    crash = rng.uniform(-1, 1, imp_len) * np.exp(-it * 3.8) * 0.25 * sec_energy
                    mix[start_idx : start_idx + imp_len, 0] += crash
                    mix[start_idx : start_idx + imp_len, 1] += crash
                imp_len = min(int(0.9 * sr), n_samples - start_idx)
                it = np.linspace(0, imp_len / sr, imp_len, endpoint=False)
                sub_drop = np.sin(2.0 * np.pi * np.cumsum(90.0 * np.exp(-it * 2.8) + 34.0) / sr) * np.exp(-it * 3.8) * 0.40 * sec_energy
                mix[start_idx : start_idx + imp_len, 0] += sub_drop
                mix[start_idx : start_idx + imp_len, 1] += sub_drop

            # 1. Real Studio TR-909 4-on-the-floor Kick, Clap, Open/Closed Hat
            if "Break" not in s_type:
                k_smp = smp_kick if is_drop_or_main else (smp_kick_short if smp_kick_short is not None else smp_kick)
                k_gain = (0.86 * sec_energy + 0.08) if is_drop_or_main else (0.50 * sec_energy + 0.05)
                if k_smp is not None:
                    _mix_sample(mix, start_idx, k_smp, k_gain, max_len=int(0.55 * sec_per_beat * sr))
                else:
                    k_len = min(int(0.26 * sec_per_beat * sr), n_samples - start_idx)
                    kt = np.linspace(0, k_len / sr, k_len, endpoint=False)
                    freq_env = 52.0 + 135.0 * np.exp(-kt * 45.0)
                    click = np.sin(2.0 * np.pi * 1900.0 * kt) * np.exp(-kt * 250.0) * 0.18
                    chest_punch = np.sin(2.0 * np.pi * 100.0 * kt) * np.exp(-kt * 24.0) * 0.30
                    body = np.sin(2.0 * np.pi * np.cumsum(freq_env) / sr) * np.exp(-kt * 11.0)
                    kick = np.tanh(1.45 * (body + chest_punch + click)) * k_gain
                    mix[start_idx : start_idx + k_len, 0] += kick
                    mix[start_idx : start_idx + k_len, 1] += kick

                if b % 2 == 1 and is_drop_or_main:
                    if smp_clap is not None:
                        _mix_sample(mix, start_idx, smp_clap, 0.38 * sec_energy)
                    else:
                        c_len = min(int(0.11 * sr), n_samples - start_idx)
                        ct = np.linspace(0, c_len / sr, c_len, endpoint=False)
                        raw_clap = rng.uniform(-1, 1, c_len) * (np.exp(-ct * 34.0) + 0.4 * np.exp(-np.maximum(0.0, ct - 0.012) * 40.0))
                        if len(raw_clap) > 24:
                            sos_cl = signal.butter(2, [900.0, 5500.0], btype="bandpass", fs=sr, output="sos")
                            raw_clap = signal.sosfilt(sos_cl, raw_clap)
                        clap = raw_clap * 0.18 * sec_energy
                        mix[start_idx : start_idx + c_len, 0] += clap
                        mix[start_idx : start_idx + c_len, 1] += clap

                hat_idx = int((b + 0.5) * sec_per_beat * sr)
                if hat_idx < n_samples:
                    if smp_open_hat is not None:
                        _mix_sample(mix, hat_idx, smp_open_hat, (0.28 if is_drop_or_main else 0.16) * sec_energy, max_len=int(0.42 * sec_per_beat * sr))
                    else:
                        h_len = min(int(0.08 * sr), n_samples - hat_idx)
                        ht = np.linspace(0, h_len / sr, h_len, endpoint=False)
                        raw_hat = rng.uniform(-1, 1, h_len) * np.exp(-ht * (42.0 if is_haiyang else 48.0))
                        if len(raw_hat) > 24:
                            lo_h = 5800.0 if is_haiyang else 4500.0
                            sos_ht = signal.butter(2, [lo_h, 11500.0], btype="bandpass", fs=sr, output="sos")
                            raw_hat = signal.sosfilt(sos_ht, raw_hat)
                        hat = raw_hat * (0.16 if is_haiyang else 0.12) * sec_energy
                        mix[hat_idx : hat_idx + h_len, 0] += hat
                        mix[hat_idx : hat_idx + h_len, 1] += hat

                # Subtle 16th-note closed hi-hat groove in Drop
                if is_drop_or_main and smp_closed_hat is not None:
                    for q in (0.25, 0.75):
                        _mix_sample(mix, int((b + q) * sec_per_beat * sr), smp_closed_hat, 0.11 * sec_energy)

                # FL Studio 4-bar / 8-bar Real Tom/Snare Fill & Phrase Crash
                if is_drop_or_main and (b % 16 == 15):
                    for sub_f in (0.0, 0.25, 0.5, 0.75):
                        f_idx = int((b + sub_f) * sec_per_beat * sr)
                        if smp_tom is not None and smp_snare is not None:
                            _mix_sample(mix, f_idx, smp_tom if sub_f < 0.5 else smp_snare, 0.30 * sec_energy, max_len=int(0.22 * sec_per_beat * sr))
                        elif f_idx < n_samples:
                            f_len = min(int(0.09 * sr), n_samples - f_idx)
                            ft = np.linspace(0, f_len / sr, f_len, endpoint=False)
                            tom = np.sin(2.0 * np.pi * (140.0 - 45.0 * sub_f) * ft) * np.exp(-ft * 26.0) * 0.20
                            sn = rng.uniform(-1, 1, f_len) * np.exp(-ft * 32.0) * 0.14
                            mix[f_idx : f_idx + f_len, 0] += (tom + sn) * sec_energy
                            mix[f_idx : f_idx + f_len, 1] += (tom + sn) * sec_energy
                if is_drop_or_main and (b % 32 == 0) and b > 0:
                    if smp_crash is not None:
                        _mix_sample(mix, start_idx, smp_crash, 0.28 * sec_energy)
                    else:
                        cr_len = min(int(1.0 * sr), n_samples - start_idx)
                        crt = np.linspace(0, cr_len / sr, cr_len, endpoint=False)
                        crash_p = rng.uniform(-1, 1, cr_len) * np.exp(-crt * 4.2) * 0.14 * sec_energy
                        mix[start_idx : start_idx + cr_len, 0] += crash_p
                        mix[start_idx : start_idx + cr_len, 1] += crash_p

            # 2. Genre-Aware FL Studio Bassline Engine (follows song's real bass_roots)
            if is_drop_or_main or "Intro" in s_type:
                b_pat = preset.get("bass_pattern", "offbeat")
                if b_pat == "rolling":
                    bass_offsets = [(0.25, 0.55), (0.5, 0.85), (0.75, 0.70)]
                elif b_pat == "driving":
                    bass_offsets = [(0.5, 0.85), (0.75, 0.55)]
                elif b_pat in ("groove", "sub"):
                    bass_offsets = [(0.0, 0.70), (0.75, 0.65)] if (b % 2 == 0) else [(0.5, 0.80)]
                elif b_pat == "rumble":
                    bass_offsets = [(0.25, 0.60), (0.5, 0.75), (0.75, 0.55)]
                else:
                    bass_offsets = [(0.5, 1.0)]

                b_note = bass_roots[bar_idx]
                while b_note > 39:
                    b_note -= 12
                while b_note < 28:
                    b_note += 12
                b_freq = 440.0 * (2.0 ** ((b_note - 69) / 12.0))
                b_drive = 2.4 if genre in ("vinahouse_dap", "haiyang_vinahouse", "techno") else 2.0
                base_bass_gain = (0.72 if is_drop_or_main else 0.36) * sec_energy

                for b_off, b_rel_gain in bass_offsets:
                    b_start = int((b + b_off) * sec_per_beat * sr)
                    if b_start < n_samples:
                        dur_factor = 0.24 if len(bass_offsets) > 1 else 0.42
                        b_len = min(int(dur_factor * sec_per_beat * sr), n_samples - b_start)
                        bt = np.linspace(0, b_len / sr, b_len, endpoint=False)
                        b_style = "808_sub" if b_pat == "sub" else ("rolling_bass" if len(bass_offsets) > 1 else "vinahouse_offbeat")
                        bass = _synth_punchy_bass(bt, b_freq, sr, style=b_style, drive=b_drive, sub_level=0.95) * (base_bass_gain * b_rel_gain)
                        if len(bass) > 32:
                            lp_cut = 210.0 if b_pat == "rumble" else 280.0
                            sos_blp = signal.butter(4, lp_cut, btype="lowpass", fs=sr, output="sos")
                            bass = signal.sosfilt(sos_blp, bass)
                        mix[b_start : b_start + b_len, 0] += bass
                        mix[b_start : b_start + b_len, 1] += bass

            # 3. Build-up snare roll (real TR-909 snare) + White Noise Riser
            if "Build" in s_type:
                sub_steps = 2 if (b % 4 < 2) else 4
                for sub in range(sub_steps):
                    s_idx = int((b + sub / sub_steps) * sec_per_beat * sr)
                    if smp_snare is not None:
                        _mix_sample(mix, s_idx, smp_snare, (0.18 + 0.14 * (sub / max(1, sub_steps))) * sec_energy, max_len=int(0.24 * sec_per_beat * sr))
                    elif s_idx < n_samples:
                        s_len = min(int(0.10 * sr), n_samples - s_idx)
                        st = np.linspace(0, s_len / sr, s_len, endpoint=False)
                        snare = rng.uniform(-1, 1, s_len) * np.exp(-st * 28.0) * 0.18 * sec_energy
                        mix[s_idx : s_idx + s_len, 0] += snare
                        mix[s_idx : s_idx + s_len, 1] += snare
                r_len = min(int(sec_per_beat * sr), n_samples - start_idx)
                riser = rng.uniform(-1, 1, r_len) * np.linspace(0.015, 0.09, r_len) * sec_energy
                synth_bus[start_idx : start_idx + r_len, 0] += riser
                synth_bus[start_idx : start_idx + r_len, 1] += riser

            # 4. Harmonically-Locked Pro FL Studio Synth Engine (ALL 12 genres, follows song's real chords!)
            has_vocal_source = vocal_mode != "instrumental" and (
                (vocal_stem_path is not None and vocal_stem_path.exists()) or (source_path is not None and source_path.exists())
            )
            lead_wave = preset.get("lead_wave", "pluck")
            chord_notes = bar_chords[bar_idx]
            synth_scale = (0.08 if has_vocal_source else 0.18) * sec_energy

            if not has_vocal_source and (is_drop_or_main or "Build" in s_type or "Break" in s_type):
                if lead_wave in ("pluck", "saw"):
                    # Syncopated Vinahouse / Tech-House Pluck
                    for step_offset, n_idx in ((0.0, 0), (0.5, 1 % len(chord_notes)), (0.75, 2 % len(chord_notes))):
                        p_idx = int((b + step_offset) * sec_per_beat * sr)
                        if p_idx < n_samples:
                            p_len = min(int(0.28 * sec_per_beat * sr), n_samples - p_idx)
                            plt = np.linspace(0, p_len / sr, p_len, endpoint=False)
                            p_freq = 440.0 * (2.0 ** ((chord_notes[n_idx] + 12 - 69) / 12.0))
                            pl, pr = _synth_triple_osc_supersaw(plt, p_freq, detune_ratio=0.005)
                            p_env = np.minimum(1.0, plt / 0.005) * np.exp(-plt * 12.5)
                            if len(pl) > 24:
                                sos_plk = signal.butter(2, 2600.0, btype="lowpass", fs=sr, output="sos")
                                pl, pr = signal.sosfilt(sos_plk, pl), signal.sosfilt(sos_plk, pr)
                            synth_bus[p_idx : p_idx + p_len, 0] += pl * p_env * synth_scale
                            synth_bus[p_idx : p_idx + p_len, 1] += pr * p_env * synth_scale
                elif lead_wave == "supersaw":
                    # EDM / Trance / Progressive / Future Bass wide chord stabs & arps
                    if genre == "future_bass" and b % 2 == 0:
                        fb_len = min(int(1.8 * sec_per_beat * sr), n_samples - start_idx)
                        fbt = np.linspace(0, fb_len / sr, fb_len, endpoint=False)
                        wobble = 0.55 + 0.45 * np.cos(2.0 * np.pi * (3.0 / sec_per_beat) * fbt)
                        fb_env = np.minimum(1.0, fbt / 0.02) * np.exp(-fbt * 1.4) * wobble
                        for c_note in chord_notes:
                            c_freq = 440.0 * (2.0 ** ((c_note - 69) / 12.0))
                            sl, sr_sig = _synth_triple_osc_supersaw(fbt, c_freq, detune_ratio=0.009)
                            synth_bus[start_idx : start_idx + fb_len, 0] += sl * fb_env * (synth_scale * 0.55)
                            synth_bus[start_idx : start_idx + fb_len, 1] += sr_sig * fb_env * (synth_scale * 0.55)
                    else:
                        for step_half in (0, 1):
                            a_idx = int((b + step_half * 0.5) * sec_per_beat * sr)
                            if a_idx < n_samples:
                                a_len = min(int(0.34 * sec_per_beat * sr), n_samples - a_idx)
                                at = np.linspace(0, a_len / sr, a_len, endpoint=False)
                                c_note = chord_notes[(b * 2 + step_half) % len(chord_notes)] + 12
                                a_freq = 440.0 * (2.0 ** ((c_note - 69) / 12.0))
                                al, ar = _synth_triple_osc_supersaw(at, a_freq, detune_ratio=0.007)
                                a_env = np.minimum(1.0, at / 0.008) * np.exp(-at * 9.0)
                                synth_bus[a_idx : a_idx + a_len, 0] += al * a_env * synth_scale
                                synth_bus[a_idx : a_idx + a_len, 1] += ar * a_env * synth_scale
                elif lead_wave in ("chord", "pad"):
                    # House / Deep House off-beat warm chord stabs
                    stab_off = 0.5 if (b % 2 == 0) else 0.75
                    s_idx = int((b + stab_off) * sec_per_beat * sr)
                    if s_idx < n_samples:
                        s_len = min(int(0.30 * sec_per_beat * sr), n_samples - s_idx)
                        st_t = np.linspace(0, s_len / sr, s_len, endpoint=False)
                        s_env = np.minimum(1.0, st_t / 0.008) * np.exp(-st_t * 10.0)
                        for c_note in chord_notes:
                            c_freq = 440.0 * (2.0 ** ((c_note - 69) / 12.0))
                            cl, cr = _synth_triple_osc_supersaw(st_t, c_freq, detune_ratio=0.004)
                            if len(cl) > 24:
                                sos_ch = signal.butter(2, 1800.0, btype="lowpass", fs=sr, output="sos")
                                cl, cr = signal.sosfilt(sos_ch, cl), signal.sosfilt(sos_ch, cr)
                            synth_bus[s_idx : s_idx + s_len, 0] += cl * s_env * (synth_scale * 0.45)
                            synth_bus[s_idx : s_idx + s_len, 1] += cr * s_env * (synth_scale * 0.45)
                elif lead_wave == "acid":
                    # Techno 16th-note 303-style acid riff
                    for q_step in (0.0, 0.25, 0.5, 0.75):
                        q_idx = int((b + q_step) * sec_per_beat * sr)
                        if q_idx < n_samples:
                            q_len = min(int(0.20 * sec_per_beat * sr), n_samples - q_idx)
                            qt = np.linspace(0, q_len / sr, q_len, endpoint=False)
                            q_note = chord_notes[int(q_step * 4) % len(chord_notes)]
                            q_freq = 440.0 * (2.0 ** ((q_note - 69) / 12.0))
                            acid_raw = 2.0 * (qt * q_freq - np.floor(0.5 + qt * q_freq))
                            if len(acid_raw) > 24:
                                sos_ac = signal.butter(2, [350.0, 2200.0], btype="bandpass", fs=sr, output="sos")
                                acid_raw = signal.sosfilt(sos_ac, acid_raw)
                            ac_env = np.minimum(1.0, qt / 0.004) * np.exp(-qt * 14.0)
                            synth_bus[q_idx : q_idx + q_len, 0] += acid_raw * ac_env * synth_scale
                            synth_bus[q_idx : q_idx + q_len, 1] += acid_raw * ac_env * synth_scale

                # Warm harmonic pad layer on bar starts (instrumental or soft background)
                if b % 4 == 0:
                    pad_len = min(int(3.9 * sec_per_beat * sr), n_samples - start_idx)
                    pt = np.linspace(0, pad_len / sr, pad_len, endpoint=False)
                    pad_env = np.minimum(1.0, pt / 0.14) * np.exp(-pt * 0.65)
                    pad_gain = (0.035 if has_vocal_source else 0.085) * sec_energy
                    for c_note in chord_notes:
                        c_freq = 440.0 * (2.0 ** ((c_note - 69) / 12.0))
                        p_l, p_r = _synth_triple_osc_supersaw(pt, c_freq, detune_ratio=0.004)
                        synth_bus[start_idx : start_idx + pad_len, 0] += p_l * pad_env * pad_gain
                        synth_bus[start_idx : start_idx + pad_len, 1] += p_r * pad_env * pad_gain

    if not using_real_beat:
        synth_bus = _apply_tempo_delay_reverb(synth_bus, sr, sec_per_beat)
        sidechain_env = (1.0 - 0.56 * np.exp(-beat_phase * 7.5)).astype(np.float32)
        mix[:, 0] += synth_bus[:, 0] * sidechain_env
        mix[:, 1] += synth_bus[:, 1] * sidechain_env

    if out_musicxml is not None:
        export_musicxml_score(out_musicxml, title=title, bpm=target_bpm, musical_key=musical_key, melody_notes=melody_notes)

    # 5. Layer time-aligned Vocal Stem (preferred) or high-pass filtered source audio
    vocal_source_used = "instrumental"
    active_vocal_file: Path | None = None
    using_clean_stem = False
    if vocal_mode != "instrumental":
        if vocal_stem_path is not None and vocal_stem_path.exists():
            active_vocal_file = vocal_stem_path
            using_clean_stem = True
            vocal_source_used = "clean_vocal_stem"
        elif source_path is not None and source_path.exists():
            active_vocal_file = source_path
            vocal_source_used = "source_highpass_fallback"

    if active_vocal_file is not None:
        load_dur = duration_seconds + 8.0
        y_raw, _ = librosa.load(
            str(active_vocal_file),
            sr=sr,
            mono=False,
            offset=max(0.0, float(source_offset_seconds)),
            duration=load_dur,
        )
        if y_raw.ndim == 2 and y_raw.shape[0] >= 2:
            if using_clean_stem:
                y_src = np.mean(y_raw, axis=0)
            else:
                # Center-channel extraction + HPSS harmonic-only isolates vocals & removes stereo instruments + drums
                mid = 0.5 * (y_raw[0] + y_raw[1])
                side = 0.5 * (y_raw[0] - y_raw[1])
                center = mid - 0.35 * np.abs(side) * np.sign(mid)
                y_src, _ = librosa.effects.hpss(center, margin=2.0)
        else:
            y_src = y_raw if y_raw.ndim == 1 else y_raw[0]
            if not using_clean_stem:
                y_src, _ = librosa.effects.hpss(y_src, margin=2.0)
        # Beat-grid alignment: detect true drum beat from full source_path (never isolated vocals!)
        beat_ref_signal = y_src
        if using_clean_stem and source_path is not None and source_path.exists():
            try:
                beat_ref_signal, _ = librosa.load(
                    str(source_path),
                    sr=sr,
                    mono=True,
                    offset=max(0.0, float(source_offset_seconds)),
                    duration=12.0,
                )
            except Exception:
                beat_ref_signal = y_src
        if len(beat_ref_signal) > sr * 2 and float(np.max(np.abs(beat_ref_signal))) > 1e-4:
            try:
                _tempo, b_frames = librosa.beat.beat_track(y=beat_ref_signal[: min(len(beat_ref_signal), sr * 12)], sr=sr)
                if len(b_frames) > 0:
                    first_beat_idx = int(librosa.frames_to_samples(b_frames[0]))
                    if 0 < first_beat_idx < min(len(y_src) - sr, sr * 4):
                        y_src = y_src[first_beat_idx:]
            except Exception:
                pass
        if source_bpm and source_bpm > 0 and abs(source_bpm - target_bpm) > 1.0:
            rate = max(0.6, min(1.5, target_bpm / source_bpm))
            y_src = librosa.effects.time_stretch(y_src, rate=rate)
        copy_len = min(len(y_src), n_samples)
        if copy_len > 0:
            vocal_sig = y_src[:copy_len].astype(np.float32)
            # Clean low-end cut so vocal never muddies kick/sub
            hp_cutoff = 115.0 if using_clean_stem else 185.0
            sos_hp_v = signal.butter(4, hp_cutoff, btype="highpass", fs=sr, output="sos")
            vocal_sig = signal.sosfilt(sos_hp_v, vocal_sig)
            # Subtle 3kHz vocal presence lift so lyrics cut cleanly above the beat
            sos_pres = signal.butter(2, [2200.0, 4800.0], btype="bandpass", fs=sr, output="sos")
            vocal_sig = vocal_sig + 0.28 * signal.sosfilt(sos_pres, vocal_sig)

            # Auto-RMS normalization so vocal/song is clearly louder than the beat
            active_mask = np.abs(vocal_sig) > 0.015
            cur_rms = float(np.sqrt(np.mean(np.square(vocal_sig[active_mask])))) if np.any(active_mask) else float(np.sqrt(np.mean(np.square(vocal_sig))))
            target_rms = (0.16 if vocal_mode == "keep_vocal" else 0.13) if using_clean_stem else (0.14 if vocal_mode == "keep_vocal" else 0.11)
            gain = min(3.2, target_rms / max(cur_rms, 1e-4))
            vocal_sig = np.tanh(1.1 * (vocal_sig * gain))

            if vocal_mode == "chop_vocal":
                vocal_sig = _apply_vocal_chop_stutter(vocal_sig, sr, sec_per_beat)
            # Club sidechain ducking (0.24 depth) so hard-hitting kick punches through cleanly
            v_duck = (1.0 - 0.24 * np.exp(-beat_phase[:copy_len] * 8.5)).astype(np.float32)
            vocal_sig = vocal_sig * v_duck
            # Clean vocal stereo width (no muddy delay/reverb echoes clashing with lyrics)
            v_l = vocal_sig.copy()
            v_r = np.zeros_like(vocal_sig)
            haas = int(0.009 * sr)
            if copy_len > haas:
                v_r[haas:] = vocal_sig[:-haas] * 0.85 + vocal_sig[haas:] * 0.15
            else:
                v_r = vocal_sig.copy()
            mix[:copy_len, 0] += v_l
            mix[:copy_len, 1] += v_r

    # Club Bus Processing: Mono Sub (<110Hz) + Soft Bus Glue Saturation
    if len(mix) > 64:
        sos_lp = signal.butter(2, 110.0, btype="lowpass", fs=sr, output="sos")
        sos_hp = signal.butter(2, 110.0, btype="highpass", fs=sr, output="sos")
        mono_mid = 0.5 * (mix[:, 0] + mix[:, 1])
        sub_mono = signal.sosfilt(sos_lp, mono_mid)
        hi_l = signal.sosfilt(sos_hp, mix[:, 0])
        hi_r = signal.sosfilt(sos_hp, mix[:, 1])
        mix[:, 0] = sub_mono + hi_l
        mix[:, 1] = sub_mono + hi_r
        mix = np.tanh(1.38 * mix) / np.tanh(1.38)

    peak = float(np.max(np.abs(mix)))
    if peak > 0.95:
        mix = mix / peak * 0.94

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), mix, sr, subtype="PCM_16")
    meta = extract_metadata_and_waveform(out_wav)
    meta["vocal_source_used"] = vocal_source_used
    return meta


MASTERING_PRESETS: dict[str, dict[str, float]] = {
    "streaming": {"target_lufs": -14.0, "eq_low_db": 0.5, "eq_mid_db": 0.0, "eq_high_db": 0.5, "limiter_ceiling_db": -1.0},
    "streaming_balanced": {"target_lufs": -14.0, "eq_low_db": 0.5, "eq_mid_db": 0.0, "eq_high_db": 0.5, "limiter_ceiling_db": -1.0},
    "club": {"target_lufs": -8.5, "eq_low_db": 2.0, "eq_mid_db": 0.0, "eq_high_db": 1.2, "limiter_ceiling_db": -0.3},
    "club_loud": {"target_lufs": -8.5, "eq_low_db": 2.0, "eq_mid_db": 0.0, "eq_high_db": 1.2, "limiter_ceiling_db": -0.3},
    "dj_mix": {"target_lufs": -10.5, "eq_low_db": 1.2, "eq_mid_db": -0.5, "eq_high_db": 1.0, "limiter_ceiling_db": -0.5},
    "hq_wav": {"target_lufs": -11.0, "eq_low_db": 0.0, "eq_mid_db": 0.0, "eq_high_db": 0.0, "limiter_ceiling_db": -0.5},
    "vinahouse_punch": {"target_lufs": -8.0, "eq_low_db": 2.8, "eq_mid_db": 0.2, "eq_high_db": 1.5, "limiter_ceiling_db": -0.2},
    "warm_analog": {"target_lufs": -11.5, "eq_low_db": 1.5, "eq_mid_db": 0.5, "eq_high_db": -0.8, "limiter_ceiling_db": -0.5},
}


def measure_audio_levels(audio_path: Path) -> dict[str, Any]:
    """Measure real Peak dBFS, RMS dBFS, approximate LUFS, and clipping on an audio file."""
    data, _sr = sf.read(str(audio_path), always_2d=True)
    if data.size == 0:
        return {"peak_dbfs": -90.0, "rms_dbfs": -90.0, "approx_lufs": -90.0, "clipping_detected": False}
    peak = float(np.max(np.abs(data)))
    rms = float(np.sqrt(np.mean(np.square(data))))
    peak_db = 20.0 * np.log10(max(peak, 1e-6))
    rms_db = 20.0 * np.log10(max(rms, 1e-6))
    return {
        "peak_dbfs": round(float(peak_db), 2),
        "rms_dbfs": round(float(rms_db), 2),
        "approx_lufs": round(float(rms_db - 0.7), 2),
        "clipping_detected": bool(peak >= 0.995),
    }


def run_ffmpeg_master_and_export(
    input_path: Path,
    output_path: Path,
    out_format: str,
    quality: str,
    sample_rate: int,
    normalize: bool,
    eq_low_db: float = 0.0,
    eq_mid_db: float = 0.0,
    eq_high_db: float = 0.0,
    target_lufs: float = -9.0,
    limiter_ceiling_db: float = -0.3,
    title: str = "",
    artist: str = "AI DJ STUDIO",
    channels: str = "stereo",
    mastering_preset: str | None = None,
    bypass_mastering: bool = False,
) -> dict[str, Any]:
    """Run real FFmpeg mastering & export pipeline (MP3, WAV, FLAC) with Peak/RMS/LUFS measurement."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if mastering_preset and mastering_preset in MASTERING_PRESETS and not bypass_mastering:
        p_cfg = MASTERING_PRESETS[mastering_preset]
        if eq_low_db == 0.0:
            eq_low_db = p_cfg["eq_low_db"]
        if eq_mid_db == 0.0:
            eq_mid_db = p_cfg["eq_mid_db"]
        if eq_high_db == 0.0:
            eq_high_db = p_cfg["eq_high_db"]
        target_lufs = p_cfg["target_lufs"]
        limiter_ceiling_db = p_cfg["limiter_ceiling_db"]

    filters: list[str] = []
    if not bypass_mastering:
        if abs(eq_low_db) > 0.05:
            filters.append(f"equalizer=f=90:t=q:w=1.0:g={eq_low_db}")
        if abs(eq_mid_db) > 0.05:
            filters.append(f"equalizer=f=1000:t=q:w=1.0:g={eq_mid_db}")
        if abs(eq_high_db) > 0.05:
            filters.append(f"equalizer=f=9000:t=q:w=1.0:g={eq_high_db}")
        if normalize:
            filters.append(f"loudnorm=I={target_lufs}:TP={limiter_ceiling_db}:LRA=7")
        else:
            limit_lin = 10 ** (limiter_ceiling_db / 20.0)
            filters.append(f"alimiter=limit={limit_lin:.4f}")

    ac = "1" if channels == "mono" else "2"
    cmd = ["ffmpeg", "-y", "-i", str(input_path), "-ar", str(sample_rate), "-ac", ac]
    if filters:
        cmd.extend(["-af", ",".join(filters)])

    if out_format == "mp3":
        bitrate = "320k" if quality == "320kbps" else "192k"
        cmd.extend(["-c:a", "libmp3lame", "-b:a", bitrate])
    elif out_format == "flac":
        cmd.extend(["-c:a", "flac"])
    else:
        codec = "pcm_s24le" if quality == "24bit" else "pcm_s16le"
        cmd.extend(["-c:a", codec])

    if title:
        cmd.extend(["-metadata", f"title={title}"])
    if artist:
        cmd.extend(["-metadata", f"artist={artist}"])
    cmd.append(str(output_path))

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg export lỗi: {proc.stderr[-500:]}")

    info = sf.info(str(output_path))
    levels = measure_audio_levels(output_path)
    return {
        "file_size_bytes": output_path.stat().st_size,
        "duration_seconds": round(float(info.duration), 3),
        "sample_rate": int(info.samplerate),
        "channels": int(info.channels),
        **levels,
    }


def render_multitrack_timeline(
    clips: list[dict[str, Any]],
    output_path: Path,
    out_format: str = "wav",
) -> dict[str, Any]:
    """Render non-destructive multi-track timeline clips using FFmpeg filter_complex."""
    if not clips:
        raise ValueError("Không có clip hợp lệ nào để render.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y"]
    filter_parts: list[str] = []
    mix_inputs: list[str] = []

    for idx, c in enumerate(clips):
        src_path = Path(c["path"])
        if not src_path.exists():
            raise FileNotFoundError(f"Không tìm thấy nguồn audio: {src_path.name}")
        cmd.extend(["-i", str(src_path)])

        c_start = max(0.0, float(c.get("clip_start", 0.0)))
        c_end = float(c.get("clip_end", 0.0))
        if c_end <= c_start:
            c_end = c_start + max(0.1, float(c.get("duration", 4.0)))
        dur = c_end - c_start

        delay_ms = max(0, int(float(c.get("timeline_position", 0.0)) * 1000))
        vol = max(0.0, min(2.0, float(c.get("volume", 0.85))))
        pan = max(-1.0, min(1.0, float(c.get("pan", 0.0))))
        left_g = round(min(1.0, 1.0 - pan) * vol, 3)
        right_g = round(min(1.0, 1.0 + pan) * vol, 3)
        fade_in = max(0.0, min(dur / 2.0, float(c.get("fade_in", 0.0))))
        fade_out = max(0.0, min(dur / 2.0, float(c.get("fade_out", 0.0))))

        chain = [f"[{idx}:a]atrim=start={c_start:.3f}:end={c_end:.3f}", "asetpts=PTS-STARTPTS", "aformat=channel_layouts=stereo:sample_rates=44100"]
        if fade_in > 0.01:
            chain.append(f"afade=t=in:st=0:d={fade_in:.3f}")
        if fade_out > 0.01:
            chain.append(f"afade=t=out:st={max(0.0, dur - fade_out):.3f}:d={fade_out:.3f}")
        chain.append(f"pan=stereo|c0={left_g}*c0|c1={right_g}*c1")
        if delay_ms > 0:
            chain.append(f"adelay={delay_ms}|{delay_ms}")

        label = f"a{idx}"
        filter_parts.append(",".join(chain) + f"[{label}]")
        mix_inputs.append(f"[{label}]")

    if len(mix_inputs) == 1:
        filter_parts.append(f"{mix_inputs[0]}alimiter=limit=0.95[outa]")
    else:
        filter_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=longest:dropout_transition=0,alimiter=limit=0.95[outa]")

    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[outa]", "-ar", "44100"])
    if out_format == "mp3":
        cmd.extend(["-c:a", "libmp3lame", "-b:a", "320k"])
    else:
        cmd.extend(["-c:a", "pcm_s16le"])
    cmd.append(str(output_path))

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg multi-track render lỗi: {proc.stderr[-500:]}")

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("File đầu ra rỗng sau khi render.")

    info = sf.info(str(output_path))
    if info.duration <= 0:
        raise RuntimeError("Thời lượng file đầu ra không hợp lệ.")

    return {
        "file_size_bytes": output_path.stat().st_size,
        "duration_seconds": round(float(info.duration), 3),
        "sample_rate": int(info.samplerate),
    }
