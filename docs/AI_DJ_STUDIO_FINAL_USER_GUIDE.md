# AI DJ STUDIO — Hướng Dẫn Sử Dụng Cuối (Final User Guide)

## 1. Cấu hình & Đăng nhập
1. Cấu hình biến môi trường từ `backend/.env.example` và `frontend/.env.example` (nhập secrets trực tiếp trên dashboard dịch vụ hoặc `.env` cục bộ).
2. Truy cập `/login` và đăng nhập bằng tài khoản chủ sở hữu (`OWNER_EMAIL` / `OWNER_PASSWORD`).

## 2. Quản lý Dự án (`/projects`)
- Tạo dự án mới bằng **Dự Án Nhanh**, tìm kiếm theo tên/thể loại/key, sắp xếp, đổi tên, nhân bản, lưu trữ hoặc xóa (có hộp thoại xác nhận).

## 3. Quy trình Studio (`/studio/[id]`)
1. **Upload**: Tải file audio (WAV, MP3, FLAC, OGG) lên Backblaze B2.
2. **Analyze**: Chạy phân tích BPM, Key, Beat Grid, Song Structure và Waveform.
3. **Stems**: Nếu đã cấu hình `CLOUD_GPU_WORKER_URL`, tách 4 stems; nếu chưa, hệ thống báo `PENDING_CONFIGURATION`.
4. **Editor**: Chỉnh sửa multi-track với Snap-to-Grid (`1/16`, `1/8`, `1/4`), Undo/Redo, Autosave.
5. **DJ Mixer**: Load Deck A/B, Play, Sync BPM, Crossfade, EQ 3-band, Filter và Effects.
6. **AI Remix & MIDI**: Dùng AI Producer Assistant (tiếng Việt), chỉnh Arrangement non-destructive, tạo MIDI có `seed`/`swing`/`time_signature`.
7. **Mixing & Mastering**: Chọn preset (`streaming`, `club`, `dj_mix`, `hq_wav`), so sánh A/B và kiểm tra Peak/RMS/LUFS.
8. **Export**: Xuất WAV (16/24-bit), MP3 (320kbps) hoặc FLAC (Stereo/Mono) trực tiếp hoặc qua Async Worker.

## 4. Quản lý Storage & Jobs (`/settings`)
- Theo dõi dung lượng Backblaze B2 thực tế, dọn file tạm `tmp/` an toàn, lọc trạng thái job, xem chi tiết, hủy hoặc thử lại (giới hạn `max_retries`).

## 5. Xử lý lỗi thường gặp
- **401 Unauthorized**: Phiên JWT hết hạn — đăng nhập lại tại `/login`.
- **429 Too Many Requests**: Nhập sai mật khẩu quá 10 lần/phút — đợi 1 phút rồi thử lại.
- **Storage Quota / Unavailable**: Kiểm tra kết nối Backblaze B2 hoặc dọn bớt export cũ.
