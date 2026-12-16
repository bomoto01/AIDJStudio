"""Run this script inside a free Google Colab notebook (T4 GPU) to expose the Demucs Stem Worker URL.

Usage in a Google Colab cell:
!git clone https://github.com/bomoto01/AIDJStudio.git
%cd AIDJStudio/stem_worker
!python colab_runner.py
"""

import os
import re
import subprocess
import time


def main():
    print("1. Installing Demucs & FastAPI dependencies...")
    subprocess.run(["pip", "install", "-q", "-r", "requirements.txt"], check=True)

    print("2. Downloading cloudflared tunnel binary...")
    if not os.path.exists("cloudflared"):
        subprocess.run(
            [
                "wget",
                "-q",
                "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
                "-O",
                "cloudflared",
            ],
            check=True,
        )
        os.chmod("cloudflared", 0o755)

    print("3. Starting Demucs Stem Worker on port 7860...")
    uvicorn_proc = subprocess.Popen(["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"])
    time.sleep(2)

    print("4. Opening free Cloudflare Tunnel...")
    tunnel = subprocess.Popen(
        ["./cloudflared", "tunnel", "--url", "http://localhost:7860"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    public_url = None
    assert tunnel.stdout is not None
    for line in tunnel.stdout:
        m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
        if m:
            public_url = m.group(0)
            print("\n" + "=" * 60)
            print("CLOUD_GPU_WORKER_URL =", public_url)
            print("=" * 60 + "\n")
            print("Copy URL trên dán vào biến CLOUD_GPU_WORKER_URL trên Render!")
            break

    try:
        uvicorn_proc.wait()
    except KeyboardInterrupt:
        tunnel.terminate()
        uvicorn_proc.terminate()


if __name__ == "__main__":
    main()
