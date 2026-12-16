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

## Cách 1: Chạy MIỄN PHÍ 100% trên Google Colab (GPU T4 — khuyên dùng)
*(Lưu ý: Hugging Face đã chuyển Docker/Gradio Spaces sang gói trả phí PRO, nên Google Colab Free là lựa chọn miễn phí + nhanh nhất).*

Mở [colab.research.google.com](https://colab.research.google.com) → chọn **Runtime → Change runtime type → T4 GPU**, chạy đúng 3 dòng sau:
```bash
!git clone https://github.com/bomoto01/AIDJStudio.git
%cd AIDJStudio/stem_worker
!python colab_runner.py
```
Copy dòng `https://...trycloudflare.com` in ra và dán vào biến **`CLOUD_GPU_WORKER_URL`** trên **Render Dashboard → Environment** → **Save**.

## Cách 2: Docker (nếu bạn có VPS / máy chủ riêng)
1. Vào [huggingface.co/spaces](https://huggingface.co/spaces) → **Create new Space**.
2. Chọn **Space SDK: Docker** (Blank), **Hardware: CPU basic (free, 2 vCPU, 16 GB RAM)**.
3. Upload 3 file trong thư mục `stem_worker/` (`Dockerfile`, `requirements.txt`, `app.py`) vào Space.
4. *(Tùy chọn bảo mật)* Trong **Space Settings → Variables and secrets**, thêm Secret `CLOUD_GPU_WORKER_TOKEN`.
5. Copy URL của Space (dạng `https://<ten-cua-ban>-<ten-space>.hf.space`) dán vào biến **`CLOUD_GPU_WORKER_URL`** trên **Render Dashboard → Environment** (và **`CLOUD_GPU_WORKER_TOKEN`** nếu có) → bấm **Save**.
