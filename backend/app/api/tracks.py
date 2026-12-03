"""Audio Import (File, Direct URL, Song Name Search), Metadata Extraction, Signed URL Streaming, and Track Deletion."""

import asyncio
from pathlib import Path
import subprocess
import tempfile
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
import httpx
from sqlalchemy.orm import Session
import yt_dlp

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner, verify_signed_media_token
from app.models.entities import BeatLibraryItem, Profile, Project, SourceTrack, UsageLog
from app.schemas.schemas import CompatibleMixRequest, TrackImportUrlRequest, TrackSearchRequest
from app.services.audio_engine import extract_metadata_and_waveform, validate_audio_extension, validate_audio_magic_bytes
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(tags=["Tracks & Media"])


def _serialize_track(t: SourceTrack, storage: StorageService) -> dict:
    return {
        "id": t.id,
        "project_id": t.project_id,
        "title": t.title,
        "original_filename": t.original_filename,
        "format": t.format,
        "file_size_bytes": t.file_size_bytes,
        "duration_seconds": t.duration_seconds,
        "sample_rate": t.sample_rate,
        "channels": t.channels,
        "waveform_peaks": t.waveform_peaks or [],
        "source_url": t.source_url,
        "stream_url": storage.get_signed_url(t.storage_key),
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


def _verify_project_owner(db: Session, project_id: str, owner_email: str) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    owner = db.query(Profile).filter(Profile.id == project.owner_id).first()
    if owner and owner.email.lower() != owner_email.lower():
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập dự án này.")
    return project


@router.get("/api/tracks/project/{project_id}")
def list_project_tracks(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    _verify_project_owner(db, project_id, owner_email)
    storage = StorageService()
    tracks = (
        db.query(SourceTrack)
        .filter(SourceTrack.project_id == project_id)
        .order_by(SourceTrack.created_at.desc())
        .all()
    )
    return {"items": [_serialize_track(t, storage) for t in tracks]}


@router.post("/api/tracks/search-name")
async def search_tracks_by_name(
    body: TrackSearchRequest,
    owner_email: Annotated[str, Depends(require_owner)],
):
    """Search public music catalog (iTunes Search API, free/no-key) returning real 30s audio previews."""
    query = body.query.strip()
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://itunes.apple.com/search",
                params={"term": query, "media": "music", "entity": "song", "limit": 8},
            )
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Không thể kết nối dịch vụ tìm kiếm nhạc công khai: {exc}",
        ) from exc

    results = []
    for item in payload.get("results", []):
        preview_url = item.get("previewUrl")
        if not preview_url:
            continue
        results.append({
            "title": item.get("trackName") or query,
            "artist": item.get("artistName") or "Unknown",
            "album": item.get("collectionName") or "",
            "artwork_url": item.get("artworkUrl100") or "",
            "preview_url": preview_url,
            "duration_seconds": round((item.get("trackTimeMillis") or 30000) / 1000.0, 1),
            "source_label": "Public Preview (30s Audio)",
        })

    return {"items": results}


CAMELOT_MAP = {
    "Am": "8A", "C": "8B", "Em": "9A", "G": "9B", "Bm": "10A", "D": "10B",
    "F#m": "11A", "A": "11B", "C#m": "12A", "E": "12B", "G#m": "1A", "B": "1B",
    "D#m": "2A", "F#": "2B", "A#m": "3A", "C#": "3B", "Fm": "4A", "G#": "4B",
    "Cm": "5A", "D#": "5B", "Gm": "6A", "A#": "6B", "Dm": "7A", "F": "7B",
}


def _camelot_compatible(k1: str, k2: str) -> tuple[bool, str]:
    c1 = CAMELOT_MAP.get(k1, "8A")
    c2 = CAMELOT_MAP.get(k2, "8A")
    n1, l1 = int(c1[:-1]), c1[-1]
    n2, l2 = int(c2[:-1]), c2[-1]
    if c1 == c2:
        return True, f"{c2} (Exact Match)"
    if n1 == n2 and l1 != l2:
        return True, f"{c2} (Relative Major/Minor)"
    if l1 == l2 and ((n1 - n2) % 12 in (1, 11)):
        return True, f"{c2} (Harmonic +/-1)"
    return False, c2


@router.post("/api/tracks/find-compatible")
async def find_compatible_mix_tracks(
    body: CompatibleMixRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Find harmonic & BPM compatible tracks from Beat Library and public catalog to mix together."""
    matches: list[dict] = []

    # 1. Check internal Beat Library
    lib_items = db.query(BeatLibraryItem).all()
    for it in lib_items:
        bpm_diff = abs(it.bpm - body.bpm)
        if bpm_diff <= 10.0 or abs(it.bpm * 2 - body.bpm) <= 10.0:
            harm_ok, cam_label = _camelot_compatible(body.musical_key, it.musical_key)
            score = max(10, int(100 - bpm_diff * 4 + (20 if harm_ok else 0)))
            matches.append({
                "id": it.id,
                "source": "library",
                "title": it.name,
                "artist": f"Library ({it.category})",
                "genre": it.genre,
                "bpm": it.bpm,
                "musical_key": it.musical_key,
                "camelot": cam_label,
                "duration_seconds": it.duration_seconds,
                "compatibility_score": min(100, score),
                "preview_url": None,
            })

    # 2. Search public catalog if query provided (or by genre/BPM keyword)
    search_term = body.query.strip() or f"{int(body.bpm)} bpm remix"
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://itunes.apple.com/search",
                params={"term": search_term, "media": "music", "entity": "song", "limit": 6},
            )
            if resp.status_code == 200:
                for item in resp.json().get("results", []):
                    p_url = item.get("previewUrl")
                    if not p_url:
                        continue
                    matches.append({
                        "id": f"pub-{item.get('trackId')}",
                        "source": "public_catalog",
                        "title": item.get("trackName") or search_term,
                        "artist": item.get("artistName") or "Artist",
                        "genre": item.get("primaryGenreName") or "Dance",
                        "bpm": body.bpm,
                        "musical_key": body.musical_key,
                        "camelot": CAMELOT_MAP.get(body.musical_key, "8A"),
                        "duration_seconds": round((item.get("trackTimeMillis") or 30000) / 1000.0, 1),
                        "compatibility_score": 85,
                        "preview_url": p_url,
                        "artwork_url": item.get("artworkUrl100") or "",
                    })
    except Exception:
        pass

    matches.sort(key=lambda x: x["compatibility_score"], reverse=True)
    return {
        "target_bpm": body.bpm,
        "target_key": body.musical_key,
        "target_camelot": CAMELOT_MAP.get(body.musical_key, "8A"),
        "items": matches[:12],
    }


def _extract_audio_with_ytdlp(url: str, max_mb: int) -> tuple[str, bytes]:
    """Extract real audio (MP3) from SoundCloud, TikTok, YouTube, etc. via yt-dlp + FFmpeg."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_tmpl = str(Path(tmpdir) / "track.%(ext)s")
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": out_tmpl,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "max_filesize": max_mb * 1024 * 1024,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = str(info.get("title") or "Imported Track")[:140]
        mp3_files = list(Path(tmpdir).glob("*.mp3"))
        if not mp3_files:
            raise RuntimeError("Không trích xuất được file audio từ nền tảng này.")
        data = mp3_files[0].read_bytes()
        if not data:
            raise RuntimeError("File audio trích xuất bị rỗng.")
        return title, data


@router.post("/api/tracks/import-url", status_code=201)
async def import_track_by_url(
    body: TrackImportUrlRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    """Download real audio from direct URL or web platforms (SoundCloud, TikTok, YouTube, etc.)."""
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    url = body.url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        raise HTTPException(status_code=400, detail="Link phải bắt đầu bằng http:// hoặc https://.")

    data = b""
    content_type = ""
    extracted_title = ""
    use_ytdlp = False

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "").lower()
            if "text/html" in content_type or "application/xhtml" in content_type:
                use_ytdlp = True
            else:
                data = resp.content
    except Exception:
        use_ytdlp = True

    if use_ytdlp:
        try:
            extracted_title, data = await asyncio.to_thread(_extract_audio_with_ytdlp, url, settings.max_upload_mb)
            content_type = "audio/mpeg"
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Không thể trích xuất audio từ link này (nền tảng nguồn có thể đang chặn server hoặc link không hợp lệ): {str(exc)[:180]}",
            ) from exc

    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Dữ liệu tải về từ link bị rỗng.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File vượt quá giới hạn {settings.max_upload_mb} MB.")

    url_path = Path(url.split("?")[0])
    raw_ext = "mp3" if use_ytdlp else url_path.suffix.lower().lstrip(".")
    if raw_ext not in {"mp3", "wav", "flac", "m4a", "ogg", "aac"}:
        if "mpeg" in content_type or "mp3" in content_type:
            raw_ext = "mp3"
        elif "wav" in content_type:
            raw_ext = "wav"
        elif "flac" in content_type:
            raw_ext = "flac"
        elif "mp4" in content_type or "m4a" in content_type or "aac" in content_type:
            raw_ext = "m4a"
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Link không trả về định dạng audio được hỗ trợ (content-type: {content_type or 'unknown'}).",
            )

    storage = StorageService(settings)
    track_id = str(uuid.uuid4())
    final_ext = raw_ext if raw_ext in {"mp3", "wav", "flac"} else "wav"
    storage_key = f"projects/{body.project_id}/sources/{track_id}.{final_ext}"
    local_final = storage.local_path_for(storage_key)

    if raw_ext in {"mp3", "wav", "flac"}:
        res_id = quota_guard.reserve(len(data))
        try:
            storage.save_bytes(storage_key, data, content_type=content_type or f"audio/{final_ext}")
        finally:
            quota_guard.release(res_id)
    else:
        # Convert m4a/ogg/aac to real WAV using FFmpeg
        tmp_path = storage.local_path_for(f"tmp/{track_id}.{raw_ext}")
        tmp_path.write_bytes(data)
        proc = subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp_path), "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", str(local_final)],
            capture_output=True,
            text=True,
            check=False,
        )
        if tmp_path.exists():
            tmp_path.unlink()
        if proc.returncode != 0:
            raise HTTPException(status_code=400, detail="Không thể giải mã audio từ link này.")
        storage.save_file(storage_key, local_final, "audio/wav")

    local_file = storage.ensure_local_copy(storage_key)
    try:
        meta = extract_metadata_and_waveform(local_file)
    except Exception as exc:
        storage.delete(storage_key)
        raise HTTPException(status_code=400, detail=f"Dữ liệu audio không hợp lệ: {exc}") from exc

    file_size = local_file.stat().st_size
    track = SourceTrack(
        id=track_id,
        project_id=body.project_id,
        title=body.title.strip() or extracted_title or url_path.stem or "Imported Track",
        original_filename=f"{extracted_title}.mp3" if extracted_title else (url_path.name or f"{track_id}.{final_ext}"),
        format=final_ext,
        storage_key=storage_key,
        storage_provider=storage.provider_name,
        file_size_bytes=file_size,
        duration_seconds=meta["duration_seconds"],
        sample_rate=meta["sample_rate"],
        channels=meta["channels"],
        waveform_peaks=meta["waveform_peaks"],
        source_url=url,
    )
    db.add(track)
    db.add(
        UsageLog(
            action="track.import_url",
            resource_type="storage",
            bytes_delta=file_size,
            meta={"project_id": body.project_id, "track_id": track_id, "source_url": url},
        )
    )
    db.commit()
    db.refresh(track)
    return _serialize_track(track, storage)


@router.post("/api/tracks/upload", status_code=201)
async def upload_track(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    project_id: str = Form(...),
    title: str = Form(""),
    file: UploadFile = File(...),
):
    project = _verify_project_owner(db, project_id, owner_email)

    filename = file.filename or "audio.wav"
    try:
        ext = validate_audio_extension(filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    data = await file.read()
    try:
        validate_audio_magic_bytes(data, ext)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    dup = (
        db.query(SourceTrack)
        .filter(
            SourceTrack.project_id == project_id,
            SourceTrack.original_filename == filename,
            SourceTrack.file_size_bytes == len(data),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="File âm thanh này đã tồn tại trong dự án (chống upload trùng).")

    reservation_id = quota_guard.reserve(len(data), settings)
    storage = StorageService(settings)
    track_id = str(uuid.uuid4())
    storage_key = f"projects/{project_id}/sources/{track_id}.{ext}"
    try:
        storage.save_bytes(storage_key, data, content_type=file.content_type or f"audio/{ext}")
        local_file = storage.ensure_local_copy(storage_key)
        meta = extract_metadata_and_waveform(local_file)
    except Exception as exc:
        try:
            storage.delete(storage_key)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=f"Upload hoặc kiểm tra âm thanh thất bại: {exc}") from exc
    finally:
        quota_guard.release(reservation_id)

    track = SourceTrack(
        id=track_id,
        project_id=project_id,
        title=title.strip() or Path(filename).stem,
        original_filename=filename,
        format=ext,
        storage_key=storage_key,
        storage_provider=storage.provider_name,
        file_size_bytes=len(data),
        duration_seconds=meta["duration_seconds"],
        sample_rate=meta["sample_rate"],
        channels=meta["channels"],
        waveform_peaks=meta["waveform_peaks"],
    )
    db.add(track)
    db.add(
        UsageLog(
            action="track.upload",
            resource_type="storage",
            bytes_delta=len(data),
            meta={"project_id": project_id, "track_id": track_id},
        )
    )
    db.commit()
    db.refresh(track)
    return _serialize_track(track, storage)


@router.delete("/api/tracks/{track_id}")
def delete_track(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    _verify_project_owner(db, track.project_id, owner_email)
    storage = StorageService()
    storage.delete(track.storage_key)
    db.delete(track)
    db.commit()
    return {"deleted": True, "id": track_id}


@router.get("/api/media/stream")
def stream_signed_media(
    key: str = Query(...),
    sig: str = Query(...),
    exp: int = Query(...),
):
    if not verify_signed_media_token(key, sig, exp):
        raise HTTPException(status_code=403, detail="Signed URL không hợp lệ hoặc đã hết hạn.")
    storage = StorageService()
    file_path = storage.local_path_for(key)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp phương tiện.")
    ext = file_path.suffix.lower().lstrip(".")
    media_map = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac", "mid": "audio/midi"}
    return FileResponse(path=str(file_path), media_type=media_map.get(ext, "application/octet-stream"), filename=file_path.name)
