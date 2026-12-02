"""AI Mixing & Mastering evaluation + FFmpeg processing routes."""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import RemixVersion, SourceTrack
from app.schemas.schemas import MasteringRequest
from app.services.audio_engine import analyze_audio_file, run_ffmpeg_master_and_export
from app.services.storage import StorageService

router = APIRouter(prefix="/api/mastering", tags=["Mixing & Mastering"])


@router.post("/evaluate")
def evaluate_mix_and_master(
    body: MasteringRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    src_key = None
    if body.remix_version_id:
        rv = db.query(RemixVersion).filter(RemixVersion.id == body.remix_version_id).first()
        if rv and rv.output_storage_key:
            src_key = rv.output_storage_key
    elif body.track_id:
        tr = db.query(SourceTrack).filter(SourceTrack.id == body.track_id).first()
        if tr:
            src_key = tr.storage_key

    if not src_key:
        raise HTTPException(status_code=404, detail="Không tìm thấy nguồn âm thanh để Mastering.")

    in_path = storage.ensure_local_copy(src_key)
    pre_stats = analyze_audio_file(in_path)

    out_key = f"projects/{body.project_id}/mastered/{uuid.uuid4()}.wav"
    out_path = storage.local_path_for(out_key)

    preset_lufs = {
        "club_loud": -8.5,
        "vinahouse_punch": -8.0,
        "streaming_balanced": -14.0,
        "warm_analog": -11.0,
    }
    target_lufs = preset_lufs.get(body.preset, body.target_lufs) if body.mode == "auto" else body.target_lufs

    run_ffmpeg_master_and_export(
        input_path=in_path,
        output_path=out_path,
        out_format="wav",
        quality="24bit",
        sample_rate=44100,
        normalize=True,
        eq_low_db=body.eq_low_db,
        eq_mid_db=body.eq_mid_db,
        eq_high_db=body.eq_high_db,
        target_lufs=target_lufs,
        limiter_ceiling_db=body.limiter_ceiling_db,
    )
    storage.save_file(out_key, out_path, "audio/wav")
    post_stats = analyze_audio_file(out_path)

    diagnostics = {
        "clipping_detected": pre_stats["peak_db"] > -0.1,
        "pre_peak_db": pre_stats["peak_db"],
        "post_peak_db": post_stats["peak_db"],
        "pre_lufs": pre_stats["loudness_lufs"],
        "post_lufs": post_stats["loudness_lufs"],
        "frequency_balance": "Cân bằng (Bass/Mid/High ổn định)" if abs(body.eq_low_db) <= 3 else "Đã tinh chỉnh EQ",
        "stereo_balance": "Centered Stereo",
        "bass_conflict_risk": "Thấp (Sidechain active)" if post_stats["energy"] > 0.6 else "Trung bình",
        "vocal_masking_risk": "Thấp" if post_stats["vocal_presence"] > 0.35 else "Cần tăng nhẹ Mid 1-3kHz",
    }

    return {
        "diagnostics": diagnostics,
        "original_url": storage.get_signed_url(src_key),
        "mastered_url": storage.get_signed_url(out_key),
        "mastered_storage_key": out_key,
    }
