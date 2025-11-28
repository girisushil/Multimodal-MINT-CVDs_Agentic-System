-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Patients Table (Relational + JSONB)
-- Mirrors FHIR 'Patient' resource.
CREATE TABLE IF NOT EXISTS patients (
    patient_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    mrn VARCHAR(50) UNIQUE NOT NULL, -- Medical Record Number
    dob DATE,
    gender VARCHAR(20),
    fhir_data JSONB NOT NULL, -- Full FHIR JSON blob
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Physiological Signals (Time-Series Hypertable)
-- Optimized for high-frequency sensor data (ECG, PPG).
CREATE TABLE IF NOT EXISTS physiological_signals (
    time TIMESTAMPTZ NOT NULL,
    patient_id UUID REFERENCES patients(patient_id) ON DELETE CASCADE,
    signal_type VARCHAR(50) NOT NULL, -- e.g., 'ECG_Lead_II', 'PPG_Red'
    value DOUBLE PRECISION NOT NULL,
    metadata JSONB -- Store sampling rate, device ID
);

-- Convert to Hypertable (Partition by time)
SELECT create_hypertable('physiological_signals', 'time', if_not_exists => TRUE);

-- Enable compression to save storage (Compress older data)
ALTER TABLE physiological_signals SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'patient_id, signal_type'
);

-- 3. Medical Knowledge & Documents (Vector Store)
-- Stores guidelines and clinical notes for RAG.
CREATE TABLE IF NOT EXISTS medical_documents (
    doc_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patients(patient_id) ON DELETE CASCADE,
    doc_type VARCHAR(50), -- 'Guideline', 'Clinical_Note', 'Radiology_Report'
    content TEXT NOT NULL,
    embedding vector(384), -- 384 dims matches 'all-MiniLM-L6-v2'
    metadata JSONB
);

-- HNSW Index for approximate nearest neighbor search (Speed over perfect accuracy)
CREATE INDEX ON medical_documents USING hnsw (embedding vector_cosine_ops);

-- 4. Imaging Metadata
-- Stores pointers to MinIO files, not the files themselves.
CREATE TABLE IF NOT EXISTS imaging_studies (
    study_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patients(patient_id),
    modality VARCHAR(20), -- 'MRI', 'CT', 'XRay'
    file_path VARCHAR(255) NOT NULL, -- Path in MinIO bucket
    acquired_at TIMESTAMPTZ,
    metadata JSONB
);