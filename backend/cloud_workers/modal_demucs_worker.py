"""Always-on Serverless GPU Demucs Stem Worker for Modal.com (Scale-to-Zero).

Deploy once with:
    pip install modal
    modal setup
    modal deploy backend/cloud_workers/modal_demucs_worker.py

Then copy the permanent HTTPS URL printed by Modal (e.g.
https://<workspace>--aidjstudio-demucs-worker-fastapi-app.modal.run)
into CLOUD_GPU_WORKER_URL in Render & backend/.env.
"""

import base64
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import modal

app = modal.App("aidjstudio-demucs-worker")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install(
        "fastapi[standard]",
        "python-multipart",
        "demucs",
        "torch",
        "torchaudio",
        "soundfile",
    )
    # Bake htdemucs & htdemucs_6s (6-stem: vocals, drums, bass, guitar, piano, other) weights
    .run_commands(
        "python -c \"import demucs.pretrained; demucs.pretrained.get_model('htdemucs'); demucs.pretrained.get_model('htdemucs_6s')\""
    )
)


@app.function(
    image=image,
    cpu=4.0,
    memory=8192,
    timeout=300,
    scaledown_window=120,
)
@modal.asgi_app()
def fastapi_app():
    from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile

    web_app = FastAPI(title="AI DJ STUDIO - Modal Demucs Worker")

    @web_app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": "demucs-stem-worker",
            "provider": "modal",
            "default_model": "htdemucs",
        }

    @web_app.post("/separate")
    async def separate(
        file: UploadFile = File(...),
        track_id: str = Form("track"),
        model: str = Form("htdemucs"),
        authorization: str | None = Header(default=None),
    ):
        expected_token = os.getenv("CLOUD_GPU_WORKER_TOKEN", "").strip()
        if expected_token:
            if not authorization or authorization != f"Bearer {expected_token}":
                raise HTTPException(status_code=401, detail="Unauthorized worker token")

        safe_model = model if model in {"htdemucs", "htdemucs_ft", "htdemucs_6s"} else "htdemucs"
        workdir = Path(tempfile.mkdtemp(prefix="modal_demucs_"))
        try:
            in_path = workdir / (Path(file.filename or "input.mp3").name)
            in_path.write_bytes(await file.read())

            out_dir = workdir / "separated"
            cmd = [
                "python",
                "-m",
                "demucs.separate",
                "-d",
                "cpu",
                "-n",
                safe_model,
                "-o",
                str(out_dir),
                str(in_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"Demucs failed: {(proc.stderr or proc.stdout)[-400:]}",
                )

            stem_folder = out_dir / safe_model / in_path.stem
            stems_b64: dict[str, str] = {}
            for stem_name in ("vocals", "drums", "bass", "guitar", "piano", "other"):
                wav_file = stem_folder / f"{stem_name}.wav"
                if wav_file.exists():
                    stems_b64[stem_name] = base64.b64encode(wav_file.read_bytes()).decode("ascii")

            if not stems_b64:
                raise HTTPException(status_code=500, detail="Demucs produced no stem files")

            return {
                "status": "completed",
                "track_id": track_id,
                "model": safe_model,
                "stems": stems_b64,
            }
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    return web_app
