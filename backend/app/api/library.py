"""Beat & Sound Library routes with Search, Favorites, User Sample Upload, Filters & Licenses."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AppSetting, AssetLicense, BeatLibraryItem, new_id
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(prefix="/api/library", tags=["Beat & Sound Library"])


def seed_library_if_empty(db: Session) -> None:
    if db.query(BeatLibraryItem).count() > 0:
        return
    cc0 = AssetLicense(
        name="CC0 Public Domain",
        spdx_id="CC0-1.0",
        commercial_allowed=True,
        attribution_required=False,
        source_url="https://creativecommons.org/publicdomain/zero/1.0/",
        notes="Miễn phí thương mại và remix không giới hạn.",
    )
    mit = AssetLicense(
        name="AI DJ Studio Built-in Synth License",
        spdx_id="MIT",
        commercial_allowed=True,
        attribution_required=False,
        source_url="",
        notes="Mẫu âm thanh tổng hợp nội bộ bằng DSP.",
    )
    db.add_all([cc0, mit])
    db.flush()

    seeds = [
        ("Vinahouse Punch Kick 140", "Kick", "vinahouse", 140.0, "Am", "Energetic", 0.95, 0.5, cc0.id),
        ("Việt Remix Sub Bass", "Bass", "viet_remix", 134.0, "Gm", "Groove", 0.85, 2.0, mit.id),
        ("EDM Festival Snare Roll", "Snare", "edm", 128.0, "C", "Uplifting", 0.9, 4.0, cc0.id),
        ("Crispy Club Clap", "Clap", "house", 124.0, "Am", "Groove", 0.78, 0.4, cc0.id),
        ("Open Hat 16th Loop", "Hi-hat", "tech_house", 127.0, "Dm", "Driving", 0.8, 2.0, cc0.id),
        ("Tribal Conga Perc", "Percussion", "house", 124.0, "Fm", "Warm", 0.7, 2.0, cc0.id),
        ("Supersaw Anthem Stack", "Supersaw", "edm", 128.0, "F", "Euphoric", 0.96, 4.0, mit.id),
        ("Acid 303 Lead", "Lead", "techno", 136.0, "Am", "Dark", 0.92, 4.0, mit.id),
        ("Trance Pluck Arp", "Pluck", "trance", 138.0, "Em", "Uplifting", 0.88, 4.0, mit.id),
        ("Deep Warm Pad", "Pad", "deep_house", 122.0, "Cm", "Chill", 0.45, 8.0, mit.id),
        ("White Noise Riser 8-Bar", "Riser", "vinahouse", 140.0, "Am", "Tension", 0.85, 8.0, mit.id),
        ("Sub Drop Impact", "Impact", "future_bass", 150.0, "Gm", "Heavy", 0.98, 2.5, cc0.id),
        ("Downlifter Sweep FX", "Sweep", "progressive_house", 128.0, "C", "Smooth", 0.65, 4.0, cc0.id),
        ("Analog FM Synth Stab", "Synth", "techno", 136.0, "Dm", "Industrial", 0.89, 1.0, mit.id),
    ]
    for name, cat, genre, bpm, key, mood, energy, dur, lic_id in seeds:
        db.add(
            BeatLibraryItem(
                name=name,
                category=cat,
                genre=genre,
                bpm=bpm,
                musical_key=key,
                mood=mood,
                energy=energy,
                duration_seconds=dur,
                license_id=lic_id,
            )
        )
    db.commit()


@router.get("")
def list_library(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    genre: str | None = Query(default=None),
    musical_key: str | None = Query(default=None),
    mood: str | None = Query(default=None),
    bpm_min: float | None = Query(default=None),
    bpm_max: float | None = Query(default=None),
    energy_min: float | None = Query(default=None),
    favorites_only: bool = Query(default=False),
):
    seed_library_if_empty(db)
    storage = StorageService()
    fav_ids = _get_favorite_ids(db)
    query = db.query(BeatLibraryItem)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                BeatLibraryItem.name.ilike(term),
                BeatLibraryItem.category.ilike(term),
                BeatLibraryItem.genre.ilike(term),
                BeatLibraryItem.mood.ilike(term),
                BeatLibraryItem.musical_key.ilike(term),
            )
        )
    if category:
        query = query.filter(BeatLibraryItem.category == category)
    if genre:
        query = query.filter(BeatLibraryItem.genre == genre)
    if musical_key:
        query = query.filter(BeatLibraryItem.musical_key == musical_key)
    if mood:
        query = query.filter(BeatLibraryItem.mood.ilike(f"%{mood}%"))
    if bpm_min is not None:
        query = query.filter(BeatLibraryItem.bpm >= bpm_min)
    if bpm_max is not None:
        query = query.filter(BeatLibraryItem.bpm <= bpm_max)
    if energy_min is not None:
        query = query.filter(BeatLibraryItem.energy >= energy_min)

    items = query.order_by(BeatLibraryItem.category.asc(), BeatLibraryItem.created_at.desc()).all()
    if favorites_only:
        items = [it for it in items if it.id in fav_ids]
    licenses = {lic.id: lic for lic in db.query(AssetLicense).all()}
    return {
        "items": [
            {
                "id": it.id,
                "name": it.name,
                "category": it.category,
                "genre": it.genre,
                "bpm": it.bpm,
                "musical_key": it.musical_key,
                "mood": it.mood,
                "energy": it.energy,
                "duration_seconds": it.duration_seconds,
                "is_favorite": it.id in fav_ids,
                "stream_url": storage.get_signed_url(it.storage_key) if it.storage_key else None,
                "license": {
                    "name": licenses[it.license_id].name,
                    "spdx_id": licenses[it.license_id].spdx_id,
                    "commercial_allowed": licenses[it.license_id].commercial_allowed,
                }
                if it.license_id in licenses
                else None,
            }
            for it in items
        ]
    }


def _key_distance_semitones(key_a: str, key_b: str) -> int:
    note_map = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
        "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    def _root(k: str) -> int:
        s = (k or "Am").strip()
        if s.endswith("m") and not s.endswith("dim"):
            s = s[:-1]
        return note_map.get(s, 9)
    diff = abs(_root(key_a) - _root(key_b)) % 12
    return min(diff, 12 - diff)


@router.get("/match")
def match_saved_beats(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    musical_key: str = Query(default="Am"),
    bpm: float = Query(default=136.0),
    limit: int = Query(default=5, ge=1, le=20),
):
    """Find saved Full Beat items in Beat Library that best match a song's Key & BPM."""
    storage = StorageService()
    candidates = (
        db.query(BeatLibraryItem)
        .filter(BeatLibraryItem.category == "Full Beat", BeatLibraryItem.storage_key.isnot(None))
        .all()
    )
    scored = []
    for it in candidates:
        k_dist = _key_distance_semitones(it.musical_key, musical_key)
        b_dist = abs(float(it.bpm) - float(bpm))
        score = round(max(0.0, 100.0 - k_dist * 10.0 - b_dist * 0.8), 1)
        scored.append((score, k_dist, b_dist, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {
        "target_key": musical_key,
        "target_bpm": bpm,
        "items": [
            {
                "id": it.id,
                "name": it.name,
                "genre": it.genre,
                "bpm": it.bpm,
                "musical_key": it.musical_key,
                "duration_seconds": it.duration_seconds,
                "key_distance": k_dist,
                "bpm_diff": round(b_dist, 1),
                "match_score": score,
                "stream_url": storage.get_signed_url(it.storage_key) if it.storage_key else None,
            }
            for score, k_dist, b_dist, it in scored[:limit]
        ],
    }


def _get_favorite_ids(db: Session) -> set[str]:
    row = db.query(AppSetting).filter(AppSetting.key == "library_favorites").first()
    if row and isinstance(row.value, dict):
        ids = row.value.get("ids")
        if isinstance(ids, list):
            return {str(i) for i in ids}
    return set()


@router.post("/{item_id}/favorite")
def toggle_favorite(
    item_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    item = db.query(BeatLibraryItem).filter(BeatLibraryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy sample trong thư viện")
    fav_ids = _get_favorite_ids(db)
    if item_id in fav_ids:
        fav_ids.remove(item_id)
        is_fav = False
    else:
        fav_ids.add(item_id)
        is_fav = True

    row = db.query(AppSetting).filter(AppSetting.key == "library_favorites").first()
    if row is None:
        row = AppSetting(key="library_favorites", value={"ids": sorted(fav_ids)})
        db.add(row)
    else:
        row.value = {"ids": sorted(fav_ids)}
    db.commit()
    return {"id": item_id, "is_favorite": is_fav}


def _is_valid_audio_magic(header: bytes) -> bool:
    if len(header) < 4:
        return False
    return (
        header.startswith(b"RIFF")
        or header.startswith(b"ID3")
        or header[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
        or header.startswith(b"fLaC")
        or header.startswith(b"OggS")
    )


@router.post("/upload", status_code=201)
async def upload_library_sample(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    name: str = Form(...),
    category: str = Form(default="Custom"),
    genre: str = Form(default="vinahouse"),
    bpm: float = Form(default=140.0),
    musical_key: str = Form(default="Am"),
    mood: str = Form(default="Custom"),
    energy: float = Form(default=0.85),
    license_spdx: str = Form(default="CC-BY-4.0"),
    license_name: str = Form(default="User Owned / Licensed Sample"),
    commercial_allowed: bool = Form(default=True),
):
    content = await file.read()
    if not content or len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File sample phải có kích thước từ 1 byte đến 20MB")
    if not _is_valid_audio_magic(content[:12]):
        raise HTTPException(status_code=400, detail="Định dạng audio không hợp lệ (chỉ hỗ trợ WAV, MP3, FLAC, OGG)")

    ext = Path(file.filename or "sample.wav").suffix.lower()
    if ext not in {".wav", ".mp3", ".flac", ".ogg"}:
        ext = ".wav"
    item_id = new_id()
    storage = StorageService()
    storage_key = f"library_samples/{item_id}{ext}"
    local_path = storage.local_path_for(storage_key)
    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_bytes(content)
    mime = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".flac": "audio/flac", ".ogg": "audio/ogg"}.get(ext, "audio/wav")
    res_id = quota_guard.reserve(len(content))
    try:
        storage.save_file(storage_key, local_path, mime)
    finally:
        quota_guard.release(res_id)

    lic_label = license_name.strip() or "User Licensed Sample"
    lic = db.query(AssetLicense).filter(AssetLicense.name == lic_label).first()
    if lic is None:
        lic = AssetLicense(
            name=lic_label,
            spdx_id=license_spdx.strip() or "CUSTOM",
            commercial_allowed=commercial_allowed,
            attribution_required=False,
            source_url="",
            notes="Sample do người dùng tải lên hợp pháp.",
        )
        db.add(lic)
        db.flush()

    item = BeatLibraryItem(
        id=item_id,
        name=name.strip() or (file.filename or "User Sample"),
        category=category.strip() or "Custom",
        genre=genre.strip() or "vinahouse",
        bpm=float(bpm),
        musical_key=musical_key.strip() or "Am",
        mood=mood.strip() or "Custom",
        energy=max(0.0, min(1.0, float(energy))),
        duration_seconds=4.0,
        storage_key=storage_key,
        license_id=lic.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "genre": item.genre,
        "bpm": item.bpm,
        "musical_key": item.musical_key,
        "mood": item.mood,
        "energy": item.energy,
        "is_favorite": False,
        "stream_url": storage.get_signed_url(storage_key),
        "license": {
            "name": lic.name,
            "spdx_id": lic.spdx_id,
            "commercial_allowed": lic.commercial_allowed,
        },
    }


@router.delete("/{item_id}")
def delete_library_item(
    item_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    item = db.query(BeatLibraryItem).filter(BeatLibraryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy sample trong thư viện")
    if item.storage_key:
        try:
            StorageService().delete_file(item.storage_key)
        except Exception:
            pass
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": item_id}
