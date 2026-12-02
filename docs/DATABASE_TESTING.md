# Hướng Dẫn Kiểm Thử Database — AI DJ STUDIO

Chạy toàn bộ kiểm thử tại thư mục `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Phạm vi kiểm thử:
- `tests/test_supabase_m3.py`: Kiểm tra `/health/database`, tương thích SQLite 20 bảng, `BigInteger` (`5_000_000_000` bytes > 32-bit), `JSONB` nested objects/arrays/null, và AI Assistant persistence + pagination trên Supabase PostgreSQL thật.
- `tests/test_b2_production.py`: Kiểm tra Backblaze B2 thực tế + Quota Guard + Strict Provider.
- `tests/test_gemini_assistant.py`: Kiểm tra Gemini API security, validation, retry & fallback.
- `tests/test_api_and_audio.py`: Kiểm tra luồng E2E Audio Production đầy đủ.
