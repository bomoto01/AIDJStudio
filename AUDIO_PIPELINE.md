# Audio Processing Pipeline — AI DJ STUDIO

1. **Import & Validation**: Kiểm tra định dạng `.mp3`, `.wav`, `.flac` và dung lượng tối đa (`MAX_UPLOAD_MB`). Đọc metadata thực tế bằng `soundfile` và trích xuất `waveform_peaks` bằng `librosa`.
2. **Music Information Retrieval (MIR)**:
   - `librosa.beat.beat_track`: phát hiện BPM, Beat Grid, Downbeat, Bar, Phrase và Tempo Stability.
   - `librosa.feature.chroma_cqt` + Krumhansl-Schmuckler profiles: ước lượng Key/Scale và chuỗi hợp âm.
   - RMS & STFT band ratio: đánh giá Energy, Mood, Vocal Presence, Loudness LUFS, Peak dB và phân đoạn cấu trúc bài hát.
3. **MIDI & Sound Synthesis**: Dùng `mido` tạo file `.mid` chuẩn và bộ tổng hợp DSP (`numpy`/`soundfile`) tạo Kick, Snare, Hi-hat, Off-beat/Rolling Bass, Supersaw Lead.
4. **Remix Rendering**: Dựng cấu trúc 6 đoạn (`Intro → Build-up → Drop 1 → Break → Drop 2 → Outro`), đồng bộ tempo bản gốc bằng `librosa.effects.time_stretch` và mixdown ra WAV 44.1kHz 16-bit.
5. **Mastering & Export**: Chạy `ffmpeg` với bộ lọc `equalizer`, `loudnorm`, `alimiter` và xuất `libmp3lame` (320kbps) hoặc `pcm_s16le`/`pcm_s24le` WAV kèm ID3 metadata.
