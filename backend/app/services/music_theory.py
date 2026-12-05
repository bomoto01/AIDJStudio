"""MuseScore-inspired Harmony, Chord Progression, Counter-Melody & MusicXML Export Engine."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
KEY_FIFTHS = {
    "C": 0, "Am": 0, "G": 1, "Em": 1, "D": 2, "Bm": 2, "A": 3, "F#m": 3,
    "E": 4, "C#m": 4, "F": -1, "Dm": -1, "Bb": -2, "Gm": -2, "Eb": -3, "Cm": -3,
}


def parse_key_root(musical_key: str) -> tuple[int, bool]:
    k = (musical_key or "Am").strip()
    is_minor = k.lower().endswith("m") and not k.lower().endswith("maj")
    base = k[:-1] if is_minor else k
    base = base.replace("Maj", "").replace("maj", "").strip()
    flat_map = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}
    base = flat_map.get(base, base)
    idx = NOTE_NAMES_SHARP.index(base) if base in NOTE_NAMES_SHARP else 9  # default A
    return 60 + idx, is_minor


def build_harmonic_progression(musical_key: str, genre: str, bars: int = 8) -> dict[str, Any]:
    """Generate diatonic chord progression, voice-led pads, arpeggio, and hook melody."""
    root_midi, is_minor = parse_key_root(musical_key)
    scale = [0, 2, 3, 5, 7, 8, 10] if is_minor else [0, 2, 4, 5, 7, 9, 11]

    # Genre-tuned Roman numeral degree progressions (0-indexed in diatonic scale)
    if is_minor:
        if genre in ("trance", "future_bass"):
            degrees = [0, 3, 6, 2]  # i - iv - VII - III
        else:
            degrees = [0, 5, 2, 6]  # i - VI - III - VII (classic Vinahouse/EDM)
    else:
        degrees = [0, 4, 5, 3]      # I - V - vi - IV

    bar_chords: list[list[int]] = []
    bass_roots: list[int] = []
    arp_notes: list[int] = []
    melody_notes: list[int] = []

    hook_offsets = [0, 2, 4, 2, 5, 4, 2, 0]
    for bar_i in range(bars):
        deg = degrees[bar_i % len(degrees)]
        triad = [root_midi - 12 + scale[(deg + k) % 7] + (12 if (deg + k) >= 7 else 0) for k in (0, 2, 4)]
        bar_chords.append(triad)
        bass_roots.append(root_midi - 24 + scale[deg])

        # 8th-note arpeggio per bar (8 steps)
        for step in range(8):
            arp_notes.append(triad[step % 3] + (12 if step % 4 == 3 else 0))

        # 4-beat hook melody aligned to chord tones
        for b in range(4):
            h_idx = (bar_i * 4 + b) % len(hook_offsets)
            m_note = root_midi + scale[(deg + hook_offsets[h_idx]) % 7]
            melody_notes.append(m_note)

    return {
        "root_midi": root_midi,
        "is_minor": is_minor,
        "scale": scale,
        "bar_chords": bar_chords,
        "bass_roots": bass_roots,
        "arp_notes": arp_notes,
        "melody_notes": melody_notes,
    }


def _midi_to_pitch_parts(midi_note: int) -> tuple[str, int, int]:
    octave = (midi_note // 12) - 1
    pc = midi_note % 12
    step_map = [
        ("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0),
        ("F", 1), ("G", 0), ("G", 1), ("A", 0), ("A", 1), ("B", 0),
    ]
    step, alter = step_map[pc]
    return step, alter, octave


def export_musicxml_score(
    out_xml: Path,
    title: str,
    bpm: float,
    musical_key: str,
    melody_notes: list[int],
) -> Path:
    """Export a MuseScore-compatible MusicXML (.musicxml) lead & harmony sheet."""
    out_xml.parent.mkdir(parents=True, exist_ok=True)
    score = ET.Element("score-partwise", version="3.1")
    work = ET.SubElement(score, "work")
    ET.SubElement(work, "work-title").text = title

    part_list = ET.SubElement(score, "part-list")
    sp = ET.SubElement(part_list, "score-part", id="P1")
    ET.SubElement(sp, "part-name").text = "AI Remix Lead"

    part = ET.SubElement(score, "part", id="P1")
    fifths = KEY_FIFTHS.get(musical_key, 0)
    total_bars = max(1, len(melody_notes) // 4)

    for bar_i in range(total_bars):
        meas = ET.SubElement(part, "measure", number=str(bar_i + 1))
        if bar_i == 0:
            attrs = ET.SubElement(meas, "attributes")
            ET.SubElement(attrs, "divisions").text = "1"
            key_el = ET.SubElement(attrs, "key")
            ET.SubElement(key_el, "fifths").text = str(fifths)
            time_el = ET.SubElement(attrs, "time")
            ET.SubElement(time_el, "beats").text = "4"
            ET.SubElement(time_el, "beat-type").text = "4"
            direction = ET.SubElement(meas, "direction", placement="above")
            ET.SubElement(direction, "sound", tempo=str(int(round(bpm))))

        for b in range(4):
            idx = bar_i * 4 + b
            m_note = melody_notes[idx] if idx < len(melody_notes) else 69
            step, alter, octave = _midi_to_pitch_parts(m_note)
            note_el = ET.SubElement(meas, "note")
            pitch_el = ET.SubElement(note_el, "pitch")
            ET.SubElement(pitch_el, "step").text = step
            if alter:
                ET.SubElement(pitch_el, "alter").text = str(alter)
            ET.SubElement(pitch_el, "octave").text = str(octave)
            ET.SubElement(note_el, "duration").text = "1"
            ET.SubElement(note_el, "type").text = "quarter"

    tree = ET.ElementTree(score)
    tree.write(str(out_xml), encoding="utf-8", xml_declaration=True)
    return out_xml
