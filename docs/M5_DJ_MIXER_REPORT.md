# M5 DJ MIXER REPORT — AI DJ STUDIO

- **File**: [DjMixerPanel.tsx](file:///d:/Project/AIDJStudio/frontend/src/components/DjMixerPanel.tsx).
- **Audio Graph mỗi Deck**:
  `HTMLAudioElement` → `MediaElementAudioSourceNode` (cache bằng `WeakMap`, không tạo trùng) → `lowshelf` (250Hz) → `peaking` (1kHz) → `highshelf` (4kHz) → `DJ Filter` (`bypass`/`lowpass`/`highpass`) → (`Dry` + `DelayNode Echo` feedback ≤ 0.6 + `ConvolverNode Reverb` synthetic impulse) → `GainNode` → `AudioContext.destination`.
- **Nâng cấp M5**:
  - **Equal-Power Crossfader**: `cos(cf * π/2)` cho Deck A và `sin(cf * π/2)` cho Deck B.
  - **Reverb**: `ConvolverNode` với synthetic stereo impulse response, có bật/tắt Bypass.
  - **Manual BPM & Sync**: Ô nhập BPM thủ công cho mỗi Deck + `SYNC BPM` tính tốc độ phát thực tế `(effBpmA * rateA) / effBpmB`.
  - **Reset FX**: Nút Reset A / Reset B đưa EQ, Filter, Echo, Reverb, Pitch về mặc định.
