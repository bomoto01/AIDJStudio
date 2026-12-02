-- =============================================================================
-- AI DJ STUDIO - SUPABASE POSTGRESQL INITIAL SCHEMA & RLS MIGRATION
-- All 18 tables with Primary Keys, Foreign Keys, Indexes, Timestamps & RLS
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. profiles
CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL DEFAULT 'Chủ sở hữu Studio',
    role TEXT NOT NULL DEFAULT 'owner' CHECK (role = 'owner'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. projects
CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    genre TEXT NOT NULL DEFAULT 'vinahouse',
    target_bpm DOUBLE PRECISION NOT NULL DEFAULT 140.0 CHECK (target_bpm BETWEEN 60 AND 200),
    target_key TEXT NOT NULL DEFAULT 'Am',
    status TEXT NOT NULL DEFAULT 'active',
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    editor_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    mixer_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_projects_owner_id ON projects(owner_id);
CREATE INDEX IF NOT EXISTS ix_projects_status ON projects(status, is_archived);

-- 3. source_tracks
CREATE TABLE IF NOT EXISTS source_tracks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    format TEXT NOT NULL CHECK (format IN ('mp3', 'wav', 'flac')),
    storage_key TEXT UNIQUE NOT NULL,
    storage_provider TEXT NOT NULL DEFAULT 'r2',
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0),
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    sample_rate INTEGER NOT NULL DEFAULT 44100,
    channels INTEGER NOT NULL DEFAULT 2,
    waveform_peaks JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_source_tracks_project_id ON source_tracks(project_id);

-- 4. audio_analysis
CREATE TABLE IF NOT EXISTS audio_analysis (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    track_id UUID NOT NULL REFERENCES source_tracks(id) ON DELETE CASCADE,
    bpm DOUBLE PRECISION NOT NULL,
    musical_key TEXT NOT NULL,
    scale TEXT NOT NULL DEFAULT 'minor',
    energy DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    mood TEXT NOT NULL DEFAULT 'Energetic',
    vocal_presence DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    tempo_stability DOUBLE PRECISION NOT NULL DEFAULT 0.95,
    chords JSONB NOT NULL DEFAULT '[]'::jsonb,
    loudness_lufs DOUBLE PRECISION NOT NULL DEFAULT -14.0,
    peak_db DOUBLE PRECISION NOT NULL DEFAULT -1.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_audio_analysis_track_id ON audio_analysis(track_id);

-- 5. song_structure_segments
CREATE TABLE IF NOT EXISTS song_structure_segments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES audio_analysis(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    start_time DOUBLE PRECISION NOT NULL CHECK (start_time >= 0),
    end_time DOUBLE PRECISION NOT NULL CHECK (end_time > start_time),
    energy_level DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.8,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_segments_analysis_id ON song_structure_segments(analysis_id);

-- 6. beat_maps
CREATE TABLE IF NOT EXISTS beat_maps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES audio_analysis(id) ON DELETE CASCADE,
    beats JSONB NOT NULL DEFAULT '[]'::jsonb,
    downbeats JSONB NOT NULL DEFAULT '[]'::jsonb,
    bars JSONB NOT NULL DEFAULT '[]'::jsonb,
    phrases JSONB NOT NULL DEFAULT '[]'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_beat_maps_analysis_id ON beat_maps(analysis_id);

-- 7. stems
CREATE TABLE IF NOT EXISTS stems (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    track_id UUID NOT NULL REFERENCES source_tracks(id) ON DELETE CASCADE,
    stem_type TEXT NOT NULL CHECK (stem_type IN ('vocal', 'drums', 'bass', 'other')),
    storage_key TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL DEFAULT 0,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    provider TEXT NOT NULL DEFAULT 'cloud_demucs',
    status TEXT NOT NULL DEFAULT 'completed',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_stems_track_id ON stems(track_id);

-- 8. asset_licenses
CREATE TABLE IF NOT EXISTS asset_licenses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    spdx_id TEXT NOT NULL DEFAULT 'CC0-1.0',
    commercial_allowed BOOLEAN NOT NULL DEFAULT TRUE,
    attribution_required BOOLEAN NOT NULL DEFAULT FALSE,
    source_url TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
);

-- 9. beat_library
CREATE TABLE IF NOT EXISTS beat_library (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    genre TEXT NOT NULL,
    bpm DOUBLE PRECISION NOT NULL DEFAULT 140.0,
    musical_key TEXT NOT NULL DEFAULT 'Am',
    mood TEXT NOT NULL DEFAULT 'Energetic',
    energy DOUBLE PRECISION NOT NULL DEFAULT 0.85,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 4.0,
    storage_key TEXT,
    license_id UUID REFERENCES asset_licenses(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_beat_library_filters ON beat_library(category, genre, bpm);

-- 10. sample_assets
CREATE TABLE IF NOT EXISTS sample_assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID REFERENCES projects(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    genre TEXT NOT NULL DEFAULT 'vinahouse',
    bpm DOUBLE PRECISION NOT NULL DEFAULT 140.0,
    musical_key TEXT NOT NULL DEFAULT 'Am',
    storage_key TEXT NOT NULL,
    midi_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    file_size_bytes BIGINT NOT NULL DEFAULT 0,
    license_id UUID REFERENCES asset_licenses(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_sample_assets_project_id ON sample_assets(project_id);

-- 11. remix_versions
CREATE TABLE IF NOT EXISTS remix_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_track_id UUID REFERENCES source_tracks(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    genre TEXT NOT NULL,
    bpm DOUBLE PRECISION NOT NULL DEFAULT 140.0,
    musical_key TEXT NOT NULL DEFAULT 'Am',
    energy DOUBLE PRECISION NOT NULL DEFAULT 0.85,
    target_duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 64.0,
    vocal_mode TEXT NOT NULL DEFAULT 'keep_vocal',
    melody_mode TEXT NOT NULL DEFAULT 'ai_lead',
    output_storage_key TEXT,
    output_duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    waveform_peaks JSONB NOT NULL DEFAULT '[]'::jsonb,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_remix_versions_project_id ON remix_versions(project_id);

-- 12. remix_tracks
CREATE TABLE IF NOT EXISTS remix_tracks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    remix_version_id UUID NOT NULL REFERENCES remix_versions(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    volume DOUBLE PRECISION NOT NULL DEFAULT 0.85,
    pan DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    muted BOOLEAN NOT NULL DEFAULT FALSE,
    solo BOOLEAN NOT NULL DEFAULT FALSE,
    effects JSONB NOT NULL DEFAULT '{}'::jsonb,
    clips JSONB NOT NULL DEFAULT '[]'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_remix_tracks_version_id ON remix_tracks(remix_version_id);

-- 13. arrangement_sections
CREATE TABLE IF NOT EXISTS arrangement_sections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    remix_version_id UUID NOT NULL REFERENCES remix_versions(id) ON DELETE CASCADE,
    section_type TEXT NOT NULL,
    bars INTEGER NOT NULL DEFAULT 16,
    start_bar INTEGER NOT NULL DEFAULT 1,
    energy DOUBLE PRECISION NOT NULL DEFAULT 0.7,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_arrangement_sections_version_id ON arrangement_sections(remix_version_id);

-- 14. audio_jobs
CREATE TABLE IF NOT EXISTS audio_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'queued', 'processing', 'completed', 'failed', 'cancelled')),
    progress INTEGER NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    idempotency_key TEXT UNIQUE,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    result JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    retries INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_audio_jobs_status_created ON audio_jobs(status, created_at);

-- 15. project_versions
CREATE TABLE IF NOT EXISTS project_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL,
    label TEXT NOT NULL DEFAULT 'Autosave',
    snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (project_id, version_number)
);
CREATE INDEX IF NOT EXISTS ix_project_versions_project_id ON project_versions(project_id);

-- 16. app_settings
CREATE TABLE IF NOT EXISTS app_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key TEXT UNIQUE NOT NULL,
    value JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 17. usage_logs
CREATE TABLE IF NOT EXISTS usage_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL DEFAULT 'api',
    bytes_delta BIGINT NOT NULL DEFAULT 0,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_usage_logs_action ON usage_logs(action);

-- 18. export_files
CREATE TABLE IF NOT EXISTS export_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    remix_version_id UUID REFERENCES remix_versions(id) ON DELETE SET NULL,
    filename TEXT NOT NULL,
    format TEXT NOT NULL CHECK (format IN ('mp3', 'wav')),
    quality TEXT NOT NULL DEFAULT '320kbps',
    sample_rate INTEGER NOT NULL DEFAULT 44100,
    normalized BOOLEAN NOT NULL DEFAULT TRUE,
    mastering_preset TEXT NOT NULL DEFAULT 'club_loud',
    storage_key TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL DEFAULT 0,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_export_files_project_id ON export_files(project_id);

-- =============================================================================
-- ROW LEVEL SECURITY (OWNER-ONLY ACCESS)
-- =============================================================================
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE source_tracks ENABLE ROW LEVEL SECURITY;
ALTER TABLE audio_analysis ENABLE ROW LEVEL SECURITY;
ALTER TABLE song_structure_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE beat_maps ENABLE ROW LEVEL SECURITY;
ALTER TABLE stems ENABLE ROW LEVEL SECURITY;
ALTER TABLE sample_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE remix_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE remix_tracks ENABLE ROW LEVEL SECURITY;
ALTER TABLE arrangement_sections ENABLE ROW LEVEL SECURITY;
ALTER TABLE audio_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE project_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE export_files ENABLE ROW LEVEL SECURITY;

CREATE POLICY owner_only_profiles ON profiles FOR ALL USING (auth.uid() = id);
CREATE POLICY owner_only_projects ON projects FOR ALL USING (auth.uid() = owner_id);
CREATE POLICY owner_only_source_tracks ON source_tracks FOR ALL USING (
    EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id AND p.owner_id = auth.uid())
);
CREATE POLICY owner_only_remix_versions ON remix_versions FOR ALL USING (
    EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id AND p.owner_id = auth.uid())
);
CREATE POLICY owner_only_export_files ON export_files FOR ALL USING (
    EXISTS (SELECT 1 FROM projects p WHERE p.id = project_id AND p.owner_id = auth.uid())
);
