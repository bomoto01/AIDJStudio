"""Beat & Sound Library routes with BPM, Key, Genre, Mood, Energy filters & Licenses."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AssetLicense, BeatLibraryItem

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
    category: str | None = Query(default=None),
    genre: str | None = Query(default=None),
    musical_key: str | None = Query(default=None),
    mood: str | None = Query(default=None),
    bpm_min: float | None = Query(default=None),
    bpm_max: float | None = Query(default=None),
    energy_min: float | None = Query(default=None),
):
    seed_library_if_empty(db)
    q = db.query(BeatLibraryItem)
    if category:
        q = q.filter(BeatLibraryItem.category == category)
    if genre:
        q = q.filter(BeatLibraryItem.genre == genre)
    if musical_key:
        q = q.filter(BeatLibraryItem.musical_key == musical_key)
    if mood:
        q = q.filter(BeatLibraryItem.mood.ilike(f"%{mood}%"))
    if bpm_min is not None:
        q = q.filter(BeatLibraryItem.bpm >= bpm_min)
    if bpm_max is not None:
        q = q.filter(BeatLibraryItem.bpm <= bpm_max)
    if energy_min is not None:
        q = q.filter(BeatLibraryItem.energy >= energy_min)

    items = q.order_by(BeatLibraryItem.category.asc()).all()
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
