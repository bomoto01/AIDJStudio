---
title: AI DJ Studio Stem Worker
emoji: 🎧
colorFrom: purple
colorTo: pink
sdk: docker
app_port: 7860
---

# AI DJ STUDIO — Cloud Demucs Stem Worker

Microservice tách 4 stems (`vocals`, `drums`, `bass`, `other`) bằng **Demucs (`htdemucs`)** để chạy miễn phí trên **Hugging Face Spaces (Docker, CPU Basic 16GB RAM)** hoặc **Google Colab / VPS**.

## Cách deploy miễn phí lên Hugging Face Spaces (3 phút)
1. Vào [huggingface.co/spaces](https://huggingface.co/spaces) → **Create new Space**.
2. Chọn **Space SDK: Docker** (Blank), **Hardware: CPU basic (free, 2 vCPU, 16 GB RAM)**.
3. Upload 3 file trong thư mục `stem_worker/` (`Dockerfile`, `requirements.txt`, `app.py`) vào Space.
4. *(Tùy chọn bảo mật)* Trong **Space Settings → Variables and secrets**, thêm Secret `CLOUD_GPU_WORKER_TOKEN`.
5. Copy URL của Space (dạng `https://<ten-cua-ban>-<ten-space>.hf.space`) dán vào biến **`CLOUD_GPU_WORKER_URL`** trên **Render Dashboard → Environment** (và **`CLOUD_GPU_WORKER_TOKEN`** nếu có) → bấm **Save**.
