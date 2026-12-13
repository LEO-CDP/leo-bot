-- ============================================================================
-- LEO BOT  |  FULL SCHEMA (fresh install)  |  multi-tenant hardened
-- Requires PostgreSQL 18+ (uuidv7()) and pgvector, PostGIS, pg_trgm.
--
-- TENANT RULES USED IN THIS FILE
--   R1. Every table carries tenant_id NOT NULL.
--   R2. Every business key is unique PER TENANT, never globally
--       (message_hash, cdp_profile_id, touchpoint_id, email, login ...).
--   R3. Every foreign key is COMPOSITE (tenant_id, x), so a row can never
--       point at another tenant's row.
--   R4. Shared public reference data (churches, weather) lives under the
--       reserved tenant 'global'. Query it with: tenant_id IN (:tenant, 'global').
--   R5. Optional: enable Row-Level Security with enable_tenant_rls() (last section).
--
-- Search for these tags to see what changed from the original schema:
--   [TENANT FIX]  tenant-isolation bug fixed
--   [FIX]         non-tenant bug that would break or silently misbehave
--   [NEW]         persona-vector tables
-- ============================================================================


-- ============================================================================
-- 0. EXTENSIONS
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector: embeddings
CREATE EXTENSION IF NOT EXISTS postgis;    -- geospatial
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- fuzzy name search


-- ============================================================================
-- 1. ENUM TYPES
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'chat_status') THEN
        CREATE TYPE chat_status AS ENUM ('active', 'closed', 'escalated', 'archived');
    END IF;

    -- Type of knowledge source (book, report, dataset, ...)
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'knowledge_source_type') THEN
        CREATE TYPE knowledge_source_type AS ENUM (
            'book_summary', 'ebook', 'report_analytics', 'uploaded_document', 'web_page',
            'research_paper', 'knowledge_base_article', 'textbook', 'white_paper',
            'news_article', 'manual', 'faq', 'policy_document', 'course_lecture',
            'presentation_slides', 'property_listing', 'project_brochure', 'floor_plan',
            'property_valuation', 'market_analysis', 'sales_contract', 'lease_agreement',
            'zoning_approval', 'construction_spec', 'handover_document', 'dataset', 'code_repository',
            'hotel_property_profile', 'room_inventory', 'travel_itinerary', 'tour_package',
            'reservation_policy', 'guest_review', 'hospitality_sop', 'destination_guide',
            'homestay_guesthouse_profile', 'restaurant_profile', 'cafe_bar_profile',
            'banquet_service', 'travel_agency_profile', 'travel_transport',
            'amusement_park_profile', 'spa_wellness_profile', 'cruise_profile', 'event_service',
            'course_syllabus', 'lesson_plan', 'lecture_notes', 'exam_paper',
            'student_handbook', 'admissions_guide', 'curriculum', 'training_material',
            'api_documentation', 'system_log', 'conversation_log', 'meeting_transcript',
            'social_media_post', 'image', 'video_transcript', 'audio_transcript', 'other'
        );
    ELSE
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'ebook';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'textbook';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'white_paper';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'news_article';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'manual';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'faq';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'policy_document';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'course_lecture';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'presentation_slides';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'property_listing';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'project_brochure';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'floor_plan';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'property_valuation';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'market_analysis';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'sales_contract';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'lease_agreement';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'zoning_approval';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'construction_spec';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'handover_document';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'hotel_property_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'room_inventory';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'travel_itinerary';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'tour_package';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'reservation_policy';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'guest_review';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'hospitality_sop';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'destination_guide';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'homestay_guesthouse_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'restaurant_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'cafe_bar_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'banquet_service';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'travel_agency_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'travel_transport';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'amusement_park_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'spa_wellness_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'cruise_profile';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'event_service';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'course_syllabus';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'lesson_plan';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'lecture_notes';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'exam_paper';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'student_handbook';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'admissions_guide';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'curriculum';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'training_material';
        ALTER TYPE knowledge_source_type ADD VALUE IF NOT EXISTS 'image';
    END IF;

    -- State of a document in the ingestion pipeline
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'processing_status') THEN
        CREATE TYPE processing_status AS ENUM ('pending', 'processing', 'active', 'failed', 'archived');
    END IF;
END
$$;


-- ============================================================================
-- 2. HELPER FUNCTIONS (timestamps)
-- ============================================================================
-- Generic: for tables whose column is called updated_at.
CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

-- [FIX] chat_messages has last_updated (not updated_at). The original trigger
-- used update_timestamp(), which raises an error on every UPDATE of that table.
CREATE OR REPLACE FUNCTION set_last_updated()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.last_updated := NOW();
    RETURN NEW;
END;
$$;


-- ============================================================================
-- 3. CUSTOMER / IDENTITY (created first: other tables reference it)
-- ============================================================================

CREATE TABLE IF NOT EXISTS legal_entities (
    id                      UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id               VARCHAR(50) NOT NULL,
    legal_entity_code       VARCHAR(100) NOT NULL,
    legal_name              TEXT NOT NULL,
    trading_name            TEXT,
    registration_number     VARCHAR(100),
    tax_code                VARCHAR(100),
    country                 VARCHAR(100) NOT NULL DEFAULT 'VN',
    timezone                VARCHAR(100) NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    default_currency        VARCHAR(10) NOT NULL DEFAULT 'VND',
    parent_legal_entity_code VARCHAR(100),
    status                  VARCHAR(20) NOT NULL DEFAULT 'active',
    metadata                JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, legal_entity_code),
    FOREIGN KEY (tenant_id, parent_legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    CHECK (legal_name <> ''),
    CHECK (status IN ('active', 'inactive', 'merged', 'archived')),
    CHECK (parent_legal_entity_code IS NULL OR parent_legal_entity_code <> legal_entity_code)
);

CREATE INDEX IF NOT EXISTS idx_legal_entities_tenant_status
    ON legal_entities (tenant_id, status, legal_entity_code);

-- ---------------------------------------------------------------------------
-- customer_profile
-- [TENANT FIX] PK was cdp_profile_id alone. Two tenants reusing the same id
-- collided. PK is now (tenant_id, cdp_profile_id).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customer_profile (
    tenant_id         VARCHAR(50) NOT NULL,
    cdp_profile_id    VARCHAR(50) NOT NULL,
    profile_kind      VARCHAR(30) NOT NULL DEFAULT 'customer',
    profile_status    VARCHAR(30) NOT NULL DEFAULT 'active',
    full_name         TEXT,
    email             TEXT,
    phone             TEXT,
    country           TEXT,
    age               INT,
    gender            TEXT,
    preferred_language VARCHAR(20),
    last_contact_at   TIMESTAMPTZ,
    data_classification VARCHAR(30) NOT NULL DEFAULT 'confidential',
    metadata          JSONB,
    profile_embedding VECTOR(768),
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    updated_at        TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, cdp_profile_id),
    CHECK (profile_kind IN ('customer', 'lead', 'partner', 'employee', 'anonymous')),
    CHECK (profile_status IN ('active', 'inactive', 'archived', 'blocked')),
    CHECK (data_classification IN ('public', 'internal', 'confidential', 'restricted'))
);

-- [FIX] pgvector has no default operator class for ivfflat; the original
-- statement (no opclass) fails. Cosine added.
CREATE INDEX IF NOT EXISTS idx_customer_profile_embedding
    ON customer_profile USING ivfflat (profile_embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_customer_profile_project
    ON customer_profile (tenant_id, (metadata ->> 'project_id'));
CREATE INDEX IF NOT EXISTS idx_customer_profile_email
    ON customer_profile (tenant_id, lower(email))
    WHERE email IS NOT NULL AND email <> '';
CREATE INDEX IF NOT EXISTS idx_customer_profile_phone
    ON customer_profile (tenant_id, phone)
    WHERE phone IS NOT NULL AND phone <> '';

-- ---------------------------------------------------------------------------
-- customer_metrics (RFM / CLV snapshot per profile)
-- [TENANT FIX] PK (tenant_id, cdp_profile_id); composite FK to customer_profile.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customer_metrics (
    tenant_id        VARCHAR(50) NOT NULL,
    cdp_profile_id   VARCHAR(50) NOT NULL,
    last_purchase    TIMESTAMPTZ,
    freq_90d         INT DEFAULT 0,
    avg_order_value  NUMERIC(18, 4) DEFAULT 0,
    monetary_90d     NUMERIC(18, 4) DEFAULT 0,
    clv_est          NUMERIC(18, 4) DEFAULT 0,
    experience_score NUMERIC(6, 2) DEFAULT 0,
    segment          VARCHAR(50),
    segment_reason   JSONB,
    updated_at       TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, cdp_profile_id),
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_metrics_last_purchase ON customer_metrics (tenant_id, last_purchase);
CREATE INDEX IF NOT EXISTS idx_metrics_freq_90d      ON customer_metrics (tenant_id, freq_90d);

-- ---------------------------------------------------------------------------
-- tenant_metrics_config (per-tenant CLV parameters)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tenant_metrics_config (
    tenant_id               VARCHAR(50) PRIMARY KEY,
    expected_lifetime_years NUMERIC(5, 2) DEFAULT 3.0,
    cac                     NUMERIC(18, 4) DEFAULT 5.0,
    clv_happy_threshold     NUMERIC(18, 4) DEFAULT 500.0,
    updated_at              TIMESTAMPTZ DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- transactional_context
-- PK already tenant-scoped. [TENANT FIX] added composite FK to customer_profile
-- so a transaction cannot reference another tenant's profile.
-- NOTE: if events can arrive BEFORE the profile exists, insert a stub
-- customer_profile row first (or drop this FK).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactional_context (
    tenant_id         VARCHAR(50) NOT NULL,
    user_id           VARCHAR(255) NOT NULL,
    txn_id            VARCHAR(50) NOT NULL,
    cdp_profile_id    VARCHAR(50),
    project_id        UUID,
    unit_id           UUID,
    source_system     VARCHAR(255),
    source_record_version TEXT,
    event_idempotency_key TEXT,
    txn_type          VARCHAR(100) NOT NULL,
    txn_status        VARCHAR(50) DEFAULT 'completed',
    txn_timestamp     TIMESTAMPTZ DEFAULT NOW(),
    amount            NUMERIC(18, 4) DEFAULT 0,
    currency          VARCHAR(10) DEFAULT 'USD',
    context_data      JSONB NOT NULL,
    embedding         VECTOR(768),
    category_label    VARCHAR(255),
    intent_label      VARCHAR(255),
    intent_confidence NUMERIC(5, 4) CHECK (intent_confidence >= 0 AND intent_confidence <= 1) DEFAULT 0,
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    updated_at        TIMESTAMPTZ DEFAULT NOW(),
    updated_by        TEXT DEFAULT 'system',
    ingested_at       TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, user_id, txn_id),
    -- ON DELETE SET NULL (col): only the profile column is nulled, never tenant_id (PG15+)
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id) ON DELETE SET NULL (cdp_profile_id)
);

CREATE INDEX IF NOT EXISTS idx_txn_user_time
    ON transactional_context (tenant_id, user_id, txn_timestamp DESC);
-- [TENANT FIX] profile-based lookups (used by refresh_customer_metrics) were not tenant-indexed
CREATE INDEX IF NOT EXISTS idx_txn_profile_time
    ON transactional_context (tenant_id, cdp_profile_id, txn_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_txn_type_status
    ON transactional_context (tenant_id, txn_type, txn_status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_txn_event_idempotency
    ON transactional_context (tenant_id, source_system, event_idempotency_key)
    WHERE event_idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_txn_context_gin
    ON transactional_context USING GIN (context_data jsonb_path_ops);
-- [FIX] opclass added (see customer_profile)
CREATE INDEX IF NOT EXISTS idx_txn_embedding_ivfflat
    ON transactional_context USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ---------------------------------------------------------------------------
-- refresh_customer_metrics(tenant)
-- [TENANT FIX] ON CONFLICT now targets (tenant_id, cdp_profile_id).
-- Logic otherwise unchanged from the original.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION refresh_customer_metrics(p_tenant_id VARCHAR(50))
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    cfg RECORD;
    rec RECORD;
BEGIN
    SELECT * INTO cfg FROM tenant_metrics_config WHERE tenant_id = p_tenant_id;

    IF NOT FOUND THEN
        cfg.expected_lifetime_years := 3.0;
        cfg.cac := 5.0;
        cfg.clv_happy_threshold := 500.0;
    END IF;

    FOR rec IN
        SELECT DISTINCT cdp_profile_id FROM customer_profile WHERE tenant_id = p_tenant_id
    LOOP
        WITH agg AS (
            SELECT
                MAX(txn_timestamp) AS last_purchase,
                COUNT(*) FILTER (WHERE txn_timestamp >= NOW() - INTERVAL '90 days')::INT AS freq_90d,
                AVG(amount) FILTER (WHERE amount > 0) AS avg_order_value,
                COALESCE(
                    SUM(amount) FILTER (WHERE txn_timestamp >= NOW() - INTERVAL '90 days' AND amount > 0),
                    0
                ) AS monetary_90d
            FROM transactional_context
            WHERE tenant_id = p_tenant_id
              AND cdp_profile_id = rec.cdp_profile_id
              AND txn_status = 'completed'
        )
        INSERT INTO customer_metrics AS cm (
            cdp_profile_id, tenant_id, last_purchase, freq_90d, avg_order_value,
            monetary_90d, clv_est, experience_score, segment, segment_reason, updated_at
        )
        SELECT
            rec.cdp_profile_id,
            p_tenant_id,
            a.last_purchase,
            COALESCE(a.freq_90d, 0),
            COALESCE(a.avg_order_value, 0),
            COALESCE(a.monetary_90d, 0),
            -- clv_est
            ROUND(
                (COALESCE(a.avg_order_value, 0) * (COALESCE(a.freq_90d, 0) * 365.0 / 90.0)
                 * cfg.expected_lifetime_years) - cfg.cac, 2
            )::NUMERIC,
            -- experience_score
            ROUND((
                CASE
                    WHEN a.last_purchase IS NULL THEN -60
                    WHEN a.last_purchase >= NOW() - INTERVAL '30 days' THEN 40
                    WHEN a.last_purchase >= NOW() - INTERVAL '90 days' THEN 10
                    ELSE -10
                END
                + LEAST(30, GREATEST(-30,
                    COALESCE(a.monetary_90d, 0)
                    / NULLIF(GREATEST(COALESCE(a.avg_order_value, 0), 1), 0)))
                + LEAST(30, COALESCE(a.freq_90d, 0) * 2)
            ), 2)::NUMERIC,
            -- segment
            CASE
                WHEN (
                    (COALESCE(a.avg_order_value, 0) * (COALESCE(a.freq_90d, 0) * 365.0 / 90.0)
                     * cfg.expected_lifetime_years) - cfg.cac
                ) >= cfg.clv_happy_threshold
                AND (
                    CASE
                        WHEN a.last_purchase IS NULL THEN -60
                        WHEN a.last_purchase >= NOW() - INTERVAL '30 days' THEN 40
                        WHEN a.last_purchase >= NOW() - INTERVAL '90 days' THEN 10
                        ELSE -10
                    END
                    + LEAST(30, GREATEST(-30,
                        COALESCE(a.monetary_90d, 0)
                        / NULLIF(GREATEST(COALESCE(a.avg_order_value, 0), 1), 0)))
                    + LEAST(30, COALESCE(a.freq_90d, 0) * 2)
                ) >= 30 THEN 'happy'
                WHEN a.last_purchase IS NULL AND COALESCE(a.freq_90d, 0) = 0 THEN 'prospective'
                WHEN COALESCE(a.freq_90d, 0) = 0 THEN 'inactive'
                WHEN (
                    (COALESCE(a.avg_order_value, 0) * (COALESCE(a.freq_90d, 0) * 365.0 / 90.0)
                     * cfg.expected_lifetime_years) - cfg.cac
                ) BETWEEN 100 AND (cfg.clv_happy_threshold - 1) THEN 'first_time'
                ELSE 'target'
            END,
            -- segment_reason
            JSONB_BUILD_OBJECT(
                'clv_calc', ROUND(
                    (COALESCE(a.avg_order_value, 0) * (COALESCE(a.freq_90d, 0) * 365.0 / 90.0)
                     * cfg.expected_lifetime_years) - cfg.cac, 2),
                'freq_90d', COALESCE(a.freq_90d, 0),
                'monetary_90d', COALESCE(a.monetary_90d, 0),
                'last_purchase', a.last_purchase
            ),
            NOW()
        FROM agg AS a
        ON CONFLICT (tenant_id, cdp_profile_id) DO UPDATE      -- [TENANT FIX]
        SET last_purchase    = EXCLUDED.last_purchase,
            freq_90d         = EXCLUDED.freq_90d,
            avg_order_value  = EXCLUDED.avg_order_value,
            monetary_90d     = EXCLUDED.monetary_90d,
            clv_est          = EXCLUDED.clv_est,
            experience_score = EXCLUDED.experience_score,
            segment          = EXCLUDED.segment,
            segment_reason   = EXCLUDED.segment_reason,
            updated_at       = NOW();
    END LOOP;
END;
$$;


-- ============================================================================
-- 4. CHAT
-- ============================================================================

-- ---------------------------------------------------------------------------
-- page_index: tenant-scoped table-of-contents vectors used by ContentIndex.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS page_index (
    id          SERIAL PRIMARY KEY,
    tenant_id   VARCHAR(50) NOT NULL DEFAULT 'default',
    page_number INT,
    toc         JSONB,
    embedding   VECTOR(768)
);

CREATE INDEX IF NOT EXISTS idx_page_index_tenant_page
    ON page_index (tenant_id, page_number);
CREATE INDEX IF NOT EXISTS idx_page_index_embedding
    ON page_index USING ivfflat (embedding vector_l2_ops) WITH (lists = 100);

-- ---------------------------------------------------------------------------
-- chat_sessions
-- [NEW] A visitor-visible chat has one durable identity. Messages, contexts,
--       and history APIs all use this composite session key.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_sessions (
    tenant_id       VARCHAR(50) NOT NULL,
    user_id         VARCHAR(255) NOT NULL,
    chat_session_id VARCHAR(64) NOT NULL,
    cdp_profile_id  VARCHAR(50),
    touchpoint_id   VARCHAR(64),
    persona_id      VARCHAR(50),
    channel         VARCHAR(50) NOT NULL DEFAULT 'webchat',
    title           VARCHAR(128),
    status          chat_status NOT NULL DEFAULT 'active',
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, user_id, chat_session_id),
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id)
        ON DELETE SET NULL (cdp_profile_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_recent
    ON chat_sessions (tenant_id, user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_retention
    ON chat_sessions (tenant_id, created_at);

CREATE OR REPLACE FUNCTION ensure_chat_session_before_message()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    resolved_session_id VARCHAR(64);
BEGIN
    resolved_session_id := NULLIF(BTRIM(NEW.chat_session_id), '');
    IF resolved_session_id IS NULL THEN
        resolved_session_id := LEFT(
            MD5(
                NEW.tenant_id || ':' || NEW.user_id || ':' || NEW.channel || ':' ||
                COALESCE(NEW.touchpoint_id, 'no-touchpoint')
            ) ||
            MD5(
                NEW.tenant_id || ':' || NEW.user_id || ':' || NEW.channel || ':' ||
                COALESCE(NEW.touchpoint_id, 'no-touchpoint') || ':chat'
            ),
            64
        );
        NEW.chat_session_id := resolved_session_id;
    END IF;

    INSERT INTO chat_sessions (
        tenant_id, user_id, chat_session_id, cdp_profile_id,
        touchpoint_id, persona_id, channel, title
    )
    VALUES (
        NEW.tenant_id, NEW.user_id, resolved_session_id, NEW.cdp_profile_id,
        NEW.touchpoint_id, NEW.persona_id, NEW.channel,
        CASE WHEN NEW.role = 'user' THEN LEFT(NEW.message, 128) ELSE NULL END
    )
    ON CONFLICT (tenant_id, user_id, chat_session_id) DO UPDATE
    SET cdp_profile_id = COALESCE(EXCLUDED.cdp_profile_id, chat_sessions.cdp_profile_id),
        touchpoint_id = COALESCE(EXCLUDED.touchpoint_id, chat_sessions.touchpoint_id),
        persona_id = COALESCE(EXCLUDED.persona_id, chat_sessions.persona_id),
        channel = CASE
            WHEN chat_sessions.channel = 'webchat' THEN EXCLUDED.channel
            ELSE chat_sessions.channel
        END,
        title = COALESCE(chat_sessions.title, EXCLUDED.title),
        updated_at = NOW();
    RETURN NEW;
END;
$$;

-- ---------------------------------------------------------------------------
-- chat_messages
-- [TENANT FIX] PK is (tenant_id, message_hash); hash input includes visitor,
--              session, role, message, and a timestamp for concurrent writes.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_messages (
    tenant_id              VARCHAR(50) NOT NULL,
    message_hash           TEXT NOT NULL,
    user_id                VARCHAR(255) NOT NULL,
    chat_session_id        VARCHAR(64) NOT NULL,
    cdp_profile_id         VARCHAR(50),
    persona_id             VARCHAR(50),
    touchpoint_id          VARCHAR(64),
    channel                VARCHAR(50) NOT NULL DEFAULT 'webchat',
    status                 chat_status DEFAULT 'active',
    role                   TEXT CHECK (role IN ('user', 'bot')),
    message                TEXT NOT NULL,
    metadata               JSONB NOT NULL DEFAULT '{}'::jsonb,
    keywords               TEXT[],
    created_at             TIMESTAMPTZ DEFAULT NOW(),
    last_intent_label      VARCHAR(255),
    last_intent_confidence NUMERIC(5, 4) CHECK (last_intent_confidence BETWEEN 0 AND 1),
    last_updated           TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, message_hash),
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id)
        ON DELETE SET NULL (cdp_profile_id),
    FOREIGN KEY (tenant_id, user_id, chat_session_id)
        REFERENCES chat_sessions (tenant_id, user_id, chat_session_id)
        ON DELETE CASCADE
);

DROP TRIGGER IF EXISTS trg_chat_messages_session ON chat_messages;
CREATE TRIGGER trg_chat_messages_session
    BEFORE INSERT ON chat_messages
    FOR EACH ROW EXECUTE FUNCTION ensure_chat_session_before_message();

-- [TENANT FIX] tenant_id leads every index so tenant filters use the index
CREATE INDEX IF NOT EXISTS idx_chat_messages_user_created_at
    ON chat_messages (tenant_id, user_id, chat_session_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session
    ON chat_messages (tenant_id, user_id, chat_session_id, touchpoint_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_messages_cdp_profile
    ON chat_messages (tenant_id, cdp_profile_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_tenant_role
    ON chat_messages (tenant_id, role);
CREATE INDEX IF NOT EXISTS idx_chat_messages_tsv
    ON chat_messages USING GIN (to_tsvector('english', message));
CREATE INDEX IF NOT EXISTS idx_chat_messages_retention
    ON chat_messages (tenant_id, created_at);

-- ---------------------------------------------------------------------------
-- chat_message_embeddings
-- [TENANT FIX] The original FK ignored tenant_id, so an embedding row could
-- carry tenant A while pointing at tenant B's message. Composite FK fixes it.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_message_embeddings (
    tenant_id    VARCHAR(50) NOT NULL,
    message_hash TEXT NOT NULL,
    embedding    VECTOR(768),
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, message_hash),
    FOREIGN KEY (tenant_id, message_hash)
        REFERENCES chat_messages (tenant_id, message_hash) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS chat_message_embeddings_embedding_idx
    ON chat_message_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 200);


-- ============================================================================
-- 5. CONVERSATION CONTEXT & TOUCHPOINTS
-- ============================================================================

-- ---------------------------------------------------------------------------
-- conversational_context
-- [TENANT FIX] PK was (user_id, touchpoint_id): the same user/touchpoint id in
-- two tenants overwrote each other. PK is now (tenant_id, user_id, touchpoint_id).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversational_context (
    tenant_id         VARCHAR(50) NOT NULL,
    user_id           VARCHAR(255) NOT NULL,
    touchpoint_id     VARCHAR(64) NOT NULL,
    chat_session_id   VARCHAR(64) NOT NULL,
    cdp_profile_id    VARCHAR(50),
    context_data      JSONB NOT NULL,
    embedding         VECTOR(768),
    intent_label      VARCHAR(255),
    intent_confidence NUMERIC(5, 4) CHECK (intent_confidence >= 0 AND intent_confidence <= 1) DEFAULT 0,
    updated_by        TEXT DEFAULT 'system',
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    updated_at        TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, user_id, touchpoint_id, chat_session_id),
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id)
        ON DELETE SET NULL (cdp_profile_id),
    FOREIGN KEY (tenant_id, user_id, chat_session_id)
        REFERENCES chat_sessions (tenant_id, user_id, chat_session_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_context_jsonb
    ON conversational_context USING GIN (context_data jsonb_path_ops);
CREATE INDEX IF NOT EXISTS idx_context_cdp_profile
    ON conversational_context (tenant_id, cdp_profile_id);
CREATE INDEX IF NOT EXISTS idx_context_session
    ON conversational_context (tenant_id, user_id, chat_session_id, touchpoint_id);
CREATE INDEX IF NOT EXISTS idx_context_retention
    ON conversational_context (tenant_id, updated_at);
-- (the old idx_context_user (user_id) is dropped: the PK now covers tenant+user lookups)

-- Unchanged: vector index, filtered to rows that have an embedding.
-- Tip: build ivfflat AFTER loading data; lists=1000 suits ~1M rows.
CREATE INDEX IF NOT EXISTS idx_context_embedding
    ON conversational_context USING ivfflat (embedding vector_cosine_ops) WITH (lists = 1000)
    WHERE embedding IS NOT NULL;
-- [TENANT FIX] intent lookups were not tenant-scoped
CREATE INDEX IF NOT EXISTS idx_context_intent_confident
    ON conversational_context (tenant_id, intent_label) WHERE intent_confidence > 0.5;

-- ---------------------------------------------------------------------------
-- touchpoints (user touchpoints, including coordinate-free web QR touchpoints)
-- [TENANT FIX] PK was touchpoint_id alone -> now (tenant_id, touchpoint_id).
-- [TENANT FIX] tenant_id DEFAULT 'default' removed: a missing tenant now fails
--              loudly instead of silently landing in a 'default' tenant.
-- [FIX]        user_id was VARCHAR(255); other tables use VARCHAR(50).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS touchpoints (
    tenant_id     VARCHAR(50) NOT NULL,
    touchpoint_id VARCHAR(64) NOT NULL,
    user_id       VARCHAR(255) NOT NULL,
    latitude      DECIMAL(9, 6) CHECK (latitude BETWEEN -90 AND 90),
    longitude     DECIMAL(9, 6) CHECK (longitude BETWEEN -180 AND 180),
    geom          GEOMETRY(Point, 4326),
    name          TEXT,
    description   TEXT,
    type          VARCHAR(50),
    keywords      TEXT[],
    content       TEXT,
    full_url      TEXT DEFAULT '',
    embedding     VECTOR(768),
    metadata      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW(),
    last_seen_at  TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (tenant_id, touchpoint_id),
    CONSTRAINT touchpoints_coordinates_together_chk CHECK (
        (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL AND geom IS NOT NULL)
    ),
    CONSTRAINT touchpoints_web_qr_nullable_chk CHECK (
        latitude IS NOT NULL
        OR type IS NOT DISTINCT FROM 'web_qr'
    )
);

-- Apply the nullable coordinate and content contract to databases created
-- from an older version of this schema as well as fresh installations above.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'touchpoints'
          AND column_name = 'content'
    ) THEN
        ALTER TABLE touchpoints ADD COLUMN content TEXT;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'touchpoints'
          AND column_name = 'full_url'
    ) THEN
        ALTER TABLE touchpoints ADD COLUMN full_url TEXT DEFAULT '';
    END IF;

    ALTER TABLE touchpoints
        ALTER COLUMN latitude DROP NOT NULL,
        ALTER COLUMN longitude DROP NOT NULL,
        ALTER COLUMN geom DROP NOT NULL;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'touchpoints'::regclass
          AND conname = 'touchpoints_coordinates_together_chk'
    ) THEN
        ALTER TABLE touchpoints
            ADD CONSTRAINT touchpoints_coordinates_together_chk CHECK (
                (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
                OR (latitude IS NOT NULL AND longitude IS NOT NULL AND geom IS NOT NULL)
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'touchpoints'::regclass
          AND conname = 'touchpoints_web_qr_nullable_chk'
    ) THEN
        ALTER TABLE touchpoints
            ADD CONSTRAINT touchpoints_web_qr_nullable_chk CHECK (
                latitude IS NOT NULL
                OR type IS NOT DISTINCT FROM 'web_qr'
            );
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_touchpoints_geom ON touchpoints USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_touchpoints_geog ON touchpoints USING GIST ((geom::geography));
CREATE INDEX IF NOT EXISTS idx_touchpoints_user ON touchpoints (tenant_id, user_id);
CREATE INDEX IF NOT EXISTS idx_touchpoints_embedding
    ON touchpoints USING hnsw (embedding vector_cosine_ops) WHERE embedding IS NOT NULL;


-- ============================================================================
-- 6. KNOWLEDGE BASE (RAG)
-- ============================================================================

-- ---------------------------------------------------------------------------
-- knowledge_sources: one row per document / source
-- [TENANT FIX] UNIQUE (tenant_id, id) lets child tables use a composite FK.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_sources (
    id          UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id   VARCHAR(50) NOT NULL,
    user_id     VARCHAR(255) NOT NULL,
    source_type knowledge_source_type DEFAULT 'other',
    name        TEXT NOT NULL,            -- e.g. 'Q3 Financial Report.pdf'
    summary     VARCHAR(500),
    code_name   VARCHAR(50) DEFAULT '',
    uri         TEXT,                     -- original file location (e.g. s3://bucket/file.md)
    public_slug VARCHAR(120),
    qr_enabled  BOOLEAN NOT NULL DEFAULT TRUE,
    qr_label    VARCHAR(255),
    status      processing_status NOT NULL DEFAULT 'pending',
    visibility_scope TEXT NOT NULL DEFAULT 'internal',
    approval_status  TEXT NOT NULL DEFAULT 'draft',
    owner_unit       TEXT,
    content_version  INT NOT NULL DEFAULT 1,
    chunk_count      INT NOT NULL DEFAULT 0,
    logical_source_id UUID NOT NULL DEFAULT uuidv7(),
    supersedes_source_id UUID,
    is_current       BOOLEAN NOT NULL DEFAULT TRUE,
    effective_from   TIMESTAMPTZ,
    effective_until  TIMESTAMPTZ,
    approved_by      TEXT,
    approved_at      TIMESTAMPTZ,
    source_record_id TEXT,
    legal_entity_code VARCHAR(100),
    project_id       UUID,
    opportunity_id   UUID,
    checksum_sha256  TEXT,
    metadata    JSONB,                    -- author, source URL, ...
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    CHECK (visibility_scope IN ('internal', 'partner', 'public')),
    CHECK (approval_status IN (
        'draft', 'pending_review', 'approved', 'rejected', 'expired', 'withdrawn'
    )),
    CONSTRAINT knowledge_sources_tenant_nonempty_chk CHECK (btrim(tenant_id) <> ''),
    CHECK (content_version > 0),
    CHECK (chunk_count >= 0),
    CONSTRAINT knowledge_sources_checksum_sha256_chk CHECK (
        checksum_sha256 IS NULL
        OR checksum_sha256 ~ '^[0-9a-fA-F]{64}$'
    ),
    CONSTRAINT knowledge_sources_summary_length_chk CHECK (
        summary IS NULL OR length(summary) <= 500
    ),
    CONSTRAINT knowledge_sources_logical_version_key
        UNIQUE (tenant_id, logical_source_id, content_version),
    CONSTRAINT knowledge_sources_current_source_fk
        FOREIGN KEY (tenant_id, supersedes_source_id)
        REFERENCES knowledge_sources (tenant_id, id),
    CHECK (effective_until IS NULL OR effective_from IS NULL OR effective_until > effective_from),
    CHECK (
        approval_status <> 'approved'
        OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_knowledge_sources_user_tenant ON knowledge_sources (tenant_id, user_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_status      ON knowledge_sources (tenant_id, status);
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_owner_recent
    ON knowledge_sources (tenant_id, user_id, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_overview
    ON knowledge_sources (tenant_id)
    INCLUDE (
        approval_status, visibility_scope, status, content_version,
        source_record_id, effective_from, effective_until, chunk_count
    );
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_scope_recent
    ON knowledge_sources (
        tenant_id, approval_status, visibility_scope, status,
        updated_at DESC, id DESC
    )
    WHERE status = 'active' AND approval_status = 'approved';
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_record_latest
    ON knowledge_sources (
        tenant_id, logical_source_id, content_version DESC, id DESC
    );
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_sources_current
    ON knowledge_sources (tenant_id, logical_source_id)
    WHERE is_current;
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_retrieval_scope
    ON knowledge_sources (
        tenant_id, status, visibility_scope, approval_status,
        legal_entity_code, project_id, opportunity_id,
        effective_from, effective_until
    );
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_public_scope
    ON knowledge_sources (
        tenant_id, project_id, approval_status, visibility_scope,
        effective_from, effective_until
    )
    WHERE status = 'active' AND visibility_scope = 'public'
      AND approval_status = 'approved';
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_sources_source_version
    ON knowledge_sources (tenant_id, source_record_id, content_version)
    WHERE source_record_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_sources_checksum_unique
    ON knowledge_sources (tenant_id, checksum_sha256)
    WHERE checksum_sha256 IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_knowledge_sources_fts
    ON knowledge_sources USING GIN (
        to_tsvector('simple'::regconfig,
            coalesce(name, '') || ' ' || coalesce(summary, '') || ' ' ||
            coalesce(code_name, '') || ' ' || coalesce(metadata::text, ''))
    );

ALTER TABLE knowledge_sources
    ADD COLUMN IF NOT EXISTS summary VARCHAR(500);
ALTER TABLE knowledge_sources
    ADD COLUMN IF NOT EXISTS public_slug VARCHAR(120);
ALTER TABLE knowledge_sources
    ADD COLUMN IF NOT EXISTS qr_enabled BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE knowledge_sources
    ADD COLUMN IF NOT EXISTS qr_label VARCHAR(255);
UPDATE knowledge_sources
SET public_slug = 'knowledge-' || replace(id::text, '-', '')
WHERE public_slug IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_sources_public_slug
    ON knowledge_sources (tenant_id, public_slug)
    WHERE public_slug IS NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'knowledge_sources_summary_length_chk'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT knowledge_sources_summary_length_chk
            CHECK (summary IS NULL OR length(summary) <= 500);
    END IF;
END
$$;

-- ---------------------------------------------------------------------------
-- knowledge_chunks: text chunks + embeddings
-- [TENANT FIX] This table had NO tenant_id, so vector search could not be
-- filtered by tenant without a join (and could leak across tenants). Added
-- tenant_id plus a composite FK to the parent source.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id             UUID NOT NULL DEFAULT uuidv7(),
    tenant_id      VARCHAR(50) NOT NULL,                 -- [TENANT FIX]
    source_id      UUID NOT NULL,
    content        TEXT NOT NULL,
    embedding      VECTOR(768) NOT NULL,
    chunk_sequence INT,                                  -- order within the document
    retrievable    BOOLEAN NOT NULL DEFAULT FALSE,
    metadata       JSONB,                                -- page number, section headers, ...
    created_at     TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT knowledge_chunks_tenant_id_id_key PRIMARY KEY (tenant_id, id),
    CONSTRAINT knowledge_chunks_source_sequence_key
        UNIQUE NULLS NOT DISTINCT (tenant_id, source_id, chunk_sequence),
    FOREIGN KEY (tenant_id, source_id)
        REFERENCES knowledge_sources (tenant_id, id) ON DELETE CASCADE,
    CHECK (btrim(tenant_id) <> ''),
    CONSTRAINT knowledge_chunks_content_not_blank_chk CHECK (btrim(content) <> ''),
    CHECK (chunk_sequence IS NULL OR chunk_sequence >= 0),
    CONSTRAINT knowledge_chunks_metadata_object_chk
        CHECK (metadata IS NULL OR jsonb_typeof(metadata) = 'object')
)
PARTITION BY HASH (tenant_id);

-- Sixteen hash partitions provide tenant-key pruning without requiring a
-- tenant-specific DDL operation whenever a connector is created.
DO $$
DECLARE
    partition_number INTEGER;
BEGIN
    FOR partition_number IN 0..15 LOOP
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS knowledge_chunks_p%s '
            'PARTITION OF knowledge_chunks '
            'FOR VALUES WITH (MODULUS 16, REMAINDER %s)',
            lpad(partition_number::text, 2, '0'),
            partition_number
        );
    END LOOP;
END
$$;

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_source
    ON knowledge_chunks (tenant_id, source_id, chunk_sequence, id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_retrievable_scope
    ON knowledge_chunks (
        tenant_id, source_id, retrievable, chunk_sequence, id
    )
    WHERE retrievable;
-- Build HNSW only for retrieval-eligible chunks so staging and historical
-- versions do not consume ANN candidates.
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding
    ON knowledge_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64)
    WHERE retrievable;
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_metadata
    ON knowledge_chunks USING GIN (metadata jsonb_path_ops);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_fts
    ON knowledge_chunks USING GIN (to_tsvector('simple', content));

CREATE OR REPLACE FUNCTION sync_knowledge_chunk_count_insert()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    WITH affected AS (
        SELECT DISTINCT tenant_id, source_id
        FROM new_knowledge_chunks
    ),
    counts AS (
        SELECT affected.tenant_id,
               affected.source_id,
               count(chunk.id)::integer AS chunk_count
        FROM affected
        LEFT JOIN knowledge_chunks AS chunk
          ON chunk.tenant_id = affected.tenant_id
         AND chunk.source_id = affected.source_id
        GROUP BY affected.tenant_id, affected.source_id
    )
    UPDATE knowledge_sources AS source
    SET chunk_count = counts.chunk_count,
        updated_at = NOW()
    FROM counts
    WHERE source.tenant_id = counts.tenant_id
      AND source.id = counts.source_id;
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION sync_knowledge_chunk_count_delete()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    WITH affected AS (
        SELECT DISTINCT tenant_id, source_id
        FROM old_knowledge_chunks
    ),
    counts AS (
        SELECT affected.tenant_id,
               affected.source_id,
               count(chunk.id)::integer AS chunk_count
        FROM affected
        LEFT JOIN knowledge_chunks AS chunk
          ON chunk.tenant_id = affected.tenant_id
         AND chunk.source_id = affected.source_id
        GROUP BY affected.tenant_id, affected.source_id
    )
    UPDATE knowledge_sources AS source
    SET chunk_count = counts.chunk_count,
        updated_at = NOW()
    FROM counts
    WHERE source.tenant_id = counts.tenant_id
      AND source.id = counts.source_id;
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION sync_knowledge_chunk_count_update()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    WITH affected AS (
        SELECT tenant_id, source_id FROM old_knowledge_chunks
        UNION
        SELECT tenant_id, source_id FROM new_knowledge_chunks
    ),
    counts AS (
        SELECT affected.tenant_id,
               affected.source_id,
               count(chunk.id)::integer AS chunk_count
        FROM affected
        LEFT JOIN knowledge_chunks AS chunk
          ON chunk.tenant_id = affected.tenant_id
         AND chunk.source_id = affected.source_id
        GROUP BY affected.tenant_id, affected.source_id
    )
    UPDATE knowledge_sources AS source
    SET chunk_count = counts.chunk_count,
        updated_at = NOW()
    FROM counts
    WHERE source.tenant_id = counts.tenant_id
      AND source.id = counts.source_id;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_knowledge_chunks_count_insert ON knowledge_chunks;
CREATE TRIGGER trg_knowledge_chunks_count_insert
    AFTER INSERT ON knowledge_chunks
    REFERENCING NEW TABLE AS new_knowledge_chunks
    FOR EACH STATEMENT
    EXECUTE FUNCTION sync_knowledge_chunk_count_insert();

DROP TRIGGER IF EXISTS trg_knowledge_chunks_count_delete ON knowledge_chunks;
CREATE TRIGGER trg_knowledge_chunks_count_delete
    AFTER DELETE ON knowledge_chunks
    REFERENCING OLD TABLE AS old_knowledge_chunks
    FOR EACH STATEMENT
    EXECUTE FUNCTION sync_knowledge_chunk_count_delete();

DROP TRIGGER IF EXISTS trg_knowledge_chunks_count_update ON knowledge_chunks;
CREATE TRIGGER trg_knowledge_chunks_count_update
    AFTER UPDATE ON knowledge_chunks
    REFERENCING OLD TABLE AS old_knowledge_chunks
                NEW TABLE AS new_knowledge_chunks
    FOR EACH STATEMENT
    EXECUTE FUNCTION sync_knowledge_chunk_count_update();

DO $$
BEGIN
    IF to_regclass('knowledge_chunks') IS NOT NULL THEN
        UPDATE knowledge_sources AS source
        SET summary = left(
            regexp_replace(
                coalesce(
                    (
                        SELECT chunk.content
                        FROM knowledge_chunks AS chunk
                        WHERE chunk.tenant_id = source.tenant_id
                          AND chunk.source_id = source.id
                        ORDER BY chunk.chunk_sequence, chunk.created_at
                        LIMIT 1
                    ),
                    source.name
                ),
                '[\s\n\r]+',
                ' ',
                'g'
            ),
            500
        )
        WHERE source.summary IS NULL;
    END IF;
END
$$;

-- ============================================================================
-- 7. CONNECTOR CONTROL PLANE
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS connector_metadata;

CREATE TABLE IF NOT EXISTS connector_metadata.data_connectors (
    id              UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id       VARCHAR(50) NOT NULL,
    connector_key   VARCHAR(150) NOT NULL,
    name            VARCHAR(255) NOT NULL,
    connector_type  VARCHAR(50) NOT NULL,
    description     TEXT,
    secret_ref      VARCHAR(500),
    enabled         BOOLEAN NOT NULL DEFAULT TRUE,
    status          VARCHAR(30) NOT NULL DEFAULT 'active',
    metadata        JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT data_connectors_tenant_id_key UNIQUE (tenant_id, id),
    CONSTRAINT data_connectors_tenant_key UNIQUE (tenant_id, connector_key),
    CONSTRAINT data_connectors_tenant_nonempty_chk CHECK (btrim(tenant_id) <> ''),
    CONSTRAINT data_connectors_status_chk
        CHECK (status IN ('active', 'disabled', 'error')),
    CONSTRAINT data_connectors_metadata_object_chk
        CHECK (jsonb_typeof(metadata) = 'object')
);

CREATE TABLE IF NOT EXISTS connector_metadata.connector_resources (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    connector_id          UUID NOT NULL,
    resource_key          VARCHAR(150) NOT NULL,
    name                  VARCHAR(255) NOT NULL,
    source_kind           VARCHAR(30) NOT NULL,
    extraction_revision   BIGINT NOT NULL DEFAULT 1,
    extraction_hash       TEXT,
    connection_config     JSONB NOT NULL DEFAULT '{}',
    extraction_config     JSONB NOT NULL DEFAULT '{}',
    mapping_config        JSONB NOT NULL DEFAULT '{}',
    approval_status       VARCHAR(30) NOT NULL DEFAULT 'draft',
    approved_by           TEXT,
    approved_at           TIMESTAMPTZ,
    enabled               BOOLEAN NOT NULL DEFAULT FALSE,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT connector_resources_tenant_id_key UNIQUE (tenant_id, id),
    CONSTRAINT connector_resources_tenant_resource_key
        UNIQUE (tenant_id, connector_id, resource_key),
    CONSTRAINT connector_resources_connector_fk
        FOREIGN KEY (tenant_id, connector_id)
        REFERENCES connector_metadata.data_connectors (tenant_id, id)
        ON DELETE CASCADE,
    CONSTRAINT connector_resources_revision_positive_chk
        CHECK (extraction_revision > 0),
    CONSTRAINT connector_resources_source_kind_chk
        CHECK (source_kind IN ('query', 'api', 'webhook', 'object_storage')),
    CONSTRAINT connector_resources_approval_chk
        CHECK (approval_status IN (
            'draft', 'pending_review', 'approved', 'rejected', 'withdrawn'
        )),
    CONSTRAINT connector_resources_approved_by_chk CHECK (
        approval_status <> 'approved'
        OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)
    ),
    CONSTRAINT connector_resources_hash_chk CHECK (
        extraction_hash IS NULL
        OR extraction_hash ~ '^[0-9a-fA-F]{64}$'
    ),
    CONSTRAINT connector_resources_configs_object_chk CHECK (
        jsonb_typeof(connection_config) = 'object'
        AND jsonb_typeof(extraction_config) = 'object'
        AND jsonb_typeof(mapping_config) = 'object'
    )
);

CREATE TABLE IF NOT EXISTS connector_metadata.connector_resource_revisions (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    resource_id           UUID NOT NULL,
    revision              BIGINT NOT NULL,
    extraction_hash       VARCHAR(64) NOT NULL,
    extraction_config     JSONB NOT NULL,
    mapping_config        JSONB NOT NULL,
    approval_status       VARCHAR(30) NOT NULL DEFAULT 'draft',
    created_by            TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    approved_by           TEXT,
    approved_at           TIMESTAMPTZ,
    CONSTRAINT connector_resource_revisions_tenant_id_key
        UNIQUE (tenant_id, id),
    CONSTRAINT connector_resource_revisions_revision_key
        UNIQUE (tenant_id, resource_id, revision),
    CONSTRAINT connector_resource_revisions_resource_fk
        FOREIGN KEY (tenant_id, resource_id)
        REFERENCES connector_metadata.connector_resources (tenant_id, id)
        ON DELETE CASCADE,
    CONSTRAINT connector_resource_revisions_revision_chk
        CHECK (revision > 0),
    CONSTRAINT connector_resource_revisions_hash_chk
        CHECK (extraction_hash ~ '^[0-9a-fA-F]{64}$'),
    CONSTRAINT connector_resource_revisions_approval_chk
        CHECK (approval_status IN (
            'draft', 'pending_review', 'approved', 'rejected', 'withdrawn'
        )),
    CONSTRAINT connector_resource_revisions_approved_by_chk CHECK (
        approval_status <> 'approved'
        OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)
    ),
    CONSTRAINT connector_resource_revisions_configs_object_chk CHECK (
        jsonb_typeof(extraction_config) = 'object'
        AND jsonb_typeof(mapping_config) = 'object'
    )
);

CREATE TABLE IF NOT EXISTS connector_metadata.connector_schedules (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    resource_id         UUID NOT NULL,
    schedule_type       VARCHAR(30) NOT NULL DEFAULT 'manual',
    cron_expression     VARCHAR(100),
    interval_seconds    INTEGER,
    timezone            VARCHAR(100) NOT NULL DEFAULT 'UTC',
    batch_size          INTEGER NOT NULL DEFAULT 500,
    max_concurrency     INTEGER NOT NULL DEFAULT 1,
    enabled             BOOLEAN NOT NULL DEFAULT TRUE,
    next_run_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT connector_schedules_tenant_id_key UNIQUE (tenant_id, id),
    CONSTRAINT connector_schedules_resource_fk
        FOREIGN KEY (tenant_id, resource_id)
        REFERENCES connector_metadata.connector_resources (tenant_id, id)
        ON DELETE CASCADE,
    CONSTRAINT connector_schedules_type_chk
        CHECK (schedule_type IN ('cron', 'interval', 'manual')),
    CONSTRAINT connector_schedules_batch_chk CHECK (batch_size > 0),
    CONSTRAINT connector_schedules_concurrency_chk
        CHECK (max_concurrency > 0),
    CONSTRAINT connector_schedules_interval_chk
        CHECK (interval_seconds IS NULL OR interval_seconds > 0)
);

CREATE TABLE IF NOT EXISTS connector_metadata.connector_sync_runs (
    id                  UUID NOT NULL DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    resource_id         UUID NOT NULL,
    schedule_id         UUID,
    dagster_run_id      VARCHAR(255),
    sync_mode           VARCHAR(30) NOT NULL,
    extraction_revision BIGINT NOT NULL,
    status              VARCHAR(30) NOT NULL DEFAULT 'pending',
    records_extracted   BIGINT NOT NULL DEFAULT 0,
    records_processed   BIGINT NOT NULL DEFAULT 0,
    records_skipped     BIGINT NOT NULL DEFAULT 0,
    records_failed      BIGINT NOT NULL DEFAULT 0,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    error_message       TEXT,
    execution_metadata  JSONB NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT connector_sync_runs_tenant_id_key PRIMARY KEY (tenant_id, id),
    CONSTRAINT connector_sync_runs_dagster_key UNIQUE (tenant_id, dagster_run_id),
    CONSTRAINT connector_sync_runs_resource_fk
        FOREIGN KEY (tenant_id, resource_id)
        REFERENCES connector_metadata.connector_resources (tenant_id, id),
    CONSTRAINT connector_sync_runs_schedule_fk
        FOREIGN KEY (tenant_id, schedule_id)
        REFERENCES connector_metadata.connector_schedules (tenant_id, id)
        ON DELETE SET NULL,
    CONSTRAINT connector_sync_runs_status_chk CHECK (
        status IN ('pending', 'claimed', 'running', 'completed', 'failed', 'cancelled')
    ),
    CONSTRAINT connector_sync_runs_mode_chk
        CHECK (sync_mode IN ('initial', 'incremental', 'manual')),
    CONSTRAINT connector_sync_runs_counters_chk CHECK (
        records_extracted >= 0
        AND records_processed >= 0
        AND records_skipped >= 0
        AND records_failed >= 0
    ),
    CONSTRAINT connector_sync_runs_metadata_object_chk
        CHECK (jsonb_typeof(execution_metadata) = 'object')
)
PARTITION BY HASH (tenant_id);

CREATE TABLE IF NOT EXISTS connector_metadata.connector_sync_batches (
    id                  UUID NOT NULL DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    run_id              UUID NOT NULL,
    batch_number        INTEGER NOT NULL,
    record_count        INTEGER NOT NULL DEFAULT 0,
    status              VARCHAR(30) NOT NULL DEFAULT 'pending',
    processing_request_id VARCHAR(255),
    acknowledged_at     TIMESTAMPTZ,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    error_message       TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT connector_sync_batches_tenant_id_key PRIMARY KEY (tenant_id, id),
    CONSTRAINT connector_sync_batches_run_batch_key
        UNIQUE (tenant_id, run_id, batch_number),
    CONSTRAINT connector_sync_batches_run_fk
        FOREIGN KEY (tenant_id, run_id)
        REFERENCES connector_metadata.connector_sync_runs (tenant_id, id)
        ON DELETE CASCADE,
    CONSTRAINT connector_sync_batches_status_chk CHECK (
        status IN ('pending', 'processing', 'acknowledged', 'failed')
    ),
    CONSTRAINT connector_sync_batches_count_chk
        CHECK (batch_number > 0 AND record_count >= 0)
)
PARTITION BY HASH (tenant_id);

DO $$
DECLARE
    partition_number INTEGER;
BEGIN
    FOR partition_number IN 0..15 LOOP
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS connector_metadata.connector_sync_runs_p%s '
            'PARTITION OF connector_metadata.connector_sync_runs '
            'FOR VALUES WITH (MODULUS 16, REMAINDER %s)',
            lpad(partition_number::text, 2, '0'),
            partition_number
        );
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS connector_metadata.connector_sync_batches_p%s '
            'PARTITION OF connector_metadata.connector_sync_batches '
            'FOR VALUES WITH (MODULUS 16, REMAINDER %s)',
            lpad(partition_number::text, 2, '0'),
            partition_number
        );
    END LOOP;
END
$$;

CREATE TABLE IF NOT EXISTS connector_metadata.connector_sync_checkpoints (
    tenant_id             VARCHAR(50) NOT NULL,
    resource_id           UUID NOT NULL,
    extraction_revision   BIGINT NOT NULL,
    extraction_hash       VARCHAR(64),
    watermark             JSONB,
    primary_key_cursor    JSONB,
    object_cursor         JSONB,
    last_success_run_id   UUID,
    last_success_at       TIMESTAMPTZ,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT connector_sync_checkpoints_pk PRIMARY KEY (tenant_id, resource_id),
    CONSTRAINT connector_sync_checkpoints_resource_fk
        FOREIGN KEY (tenant_id, resource_id)
        REFERENCES connector_metadata.connector_resources (tenant_id, id)
        ON DELETE CASCADE,
    CONSTRAINT connector_sync_checkpoints_run_fk
        FOREIGN KEY (tenant_id, last_success_run_id)
        REFERENCES connector_metadata.connector_sync_runs (tenant_id, id)
        ON DELETE SET NULL,
    CONSTRAINT connector_sync_checkpoints_revision_positive_chk
        CHECK (extraction_revision > 0),
    CONSTRAINT connector_sync_checkpoints_hash_chk CHECK (
        extraction_hash IS NULL
        OR extraction_hash ~ '^[0-9a-fA-F]{64}$'
    )
);

CREATE INDEX IF NOT EXISTS connector_resources_enabled_due_ix
    ON connector_metadata.connector_resources (
        tenant_id, connector_id, enabled, approval_status, updated_at DESC
    );
CREATE INDEX IF NOT EXISTS connector_resource_revisions_recent_ix
    ON connector_metadata.connector_resource_revisions (
        tenant_id, resource_id, revision DESC
    );
CREATE INDEX IF NOT EXISTS connector_schedules_due_ix
    ON connector_metadata.connector_schedules (
        tenant_id, enabled, next_run_at
    )
    WHERE enabled;
CREATE INDEX IF NOT EXISTS connector_sync_runs_resource_recent_ix
    ON connector_metadata.connector_sync_runs (
        tenant_id, resource_id, created_at DESC, id DESC
    );
CREATE INDEX IF NOT EXISTS connector_sync_runs_active_ix
    ON connector_metadata.connector_sync_runs (tenant_id, resource_id, status)
    WHERE status IN ('pending', 'claimed', 'running');
CREATE INDEX IF NOT EXISTS connector_sync_batches_pending_ix
    ON connector_metadata.connector_sync_batches (
        tenant_id, run_id, batch_number
    )
    WHERE status IN ('pending', 'processing', 'failed');


-- ============================================================================
-- 8. SHARED REFERENCE DATA  (tenant_id = 'global' means "visible to every tenant")
-- ============================================================================

-- ---------------------------------------------------------------------------
-- geo_places (Catholic churches in Vietnam)
-- [TENANT FIX] Had no tenant_id. Added, default 'global' (shared catalogue).
--   A tenant may store its own private places under its own tenant_id.
-- [TENANT FIX] Upsert key is now UNIQUE (tenant_id, geo_place_id).
-- [FIX] Removed duplicate indexes and the duplicate updated_at trigger.
-- Query pattern: WHERE tenant_id IN (:tenant, 'global')
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS geo_places (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL DEFAULT 'global',   -- [TENANT FIX]
    -- identity (upsert key is (tenant_id, geo_place_id); name is NOT unique)
    geo_place_id        TEXT NOT NULL,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL DEFAULT 'Church',
    tags                TEXT[] NOT NULL DEFAULT '{}',
    -- location
    address             TEXT,
    region_id           TEXT,            -- e.g. VN-HO-CHI-MINH
    pluscode            TEXT,            -- not unique: places can share a cell
    latitude            NUMERIC(9, 6),
    longitude           NUMERIC(9, 6),
    geom                GEOMETRY(Point, 4326),
    geo_maps_uri        TEXT,
    -- contact
    phone               TEXT,
    website             TEXT,
    -- ratings
    rating              NUMERIC(2, 1),
    rating_count        INTEGER,
    description         TEXT,
    -- image
    image_url           TEXT,
    image_source        TEXT,            -- 'brave' | 'wikimedia' | 'google'
    image_attribution   TEXT,
    geo_photo_name      TEXT,            -- durable ref; photoUri expires
    geo_photo_author    TEXT,
    data_checked_at     TIMESTAMPTZ,
    -- Mass schedule, e.g.
    -- {"found":true,"via":"website","confidence":0.9,"source_url":"...","notes":null,
    --  "schedule":[{"days":["mon","tue"],"times":["05:00","17:30"],"note":null}]}
    schedule_operation  JSONB,
    schedule_source     TEXT,
    schedule_checked_at TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT places_tenant_geo_place_id_uq UNIQUE (tenant_id, geo_place_id),   -- [TENANT FIX]
    CONSTRAINT places_geo_place_id_prefix_chk CHECK (geo_place_id ~ '^[a-z][a-z0-9_]*:.+$'),
    CONSTRAINT places_rating_chk       CHECK (rating IS NULL OR rating BETWEEN 0 AND 5),
    CONSTRAINT places_rating_count_chk CHECK (rating_count IS NULL OR rating_count >= 0),
    CONSTRAINT places_image_source_chk CHECK (image_source IS NULL OR image_source IN ('brave', 'wikimedia', 'google')),
    CONSTRAINT places_schedule_operation_chk
        CHECK (schedule_operation IS NULL OR jsonb_typeof(schedule_operation) = 'object'),
    -- (named "vn" originally but only checks valid WGS84 ranges; name kept for compatibility)
    CONSTRAINT places_geom_vn_chk CHECK (ST_Y(geom) BETWEEN -90 AND 90 AND ST_X(geom) BETWEEN -180 AND 180)
);

CREATE INDEX IF NOT EXISTS places_tenant_ix        ON geo_places (tenant_id);
CREATE INDEX IF NOT EXISTS places_geom_gix         ON geo_places USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_places_geog         ON geo_places USING GIST ((geom::geography));
CREATE INDEX IF NOT EXISTS places_region_ix        ON geo_places (tenant_id, region_id);
CREATE INDEX IF NOT EXISTS places_pluscode_ix      ON geo_places (pluscode);
CREATE INDEX IF NOT EXISTS places_tags_gin         ON geo_places USING GIN (tags);
CREATE INDEX IF NOT EXISTS places_name_trgm_gin    ON geo_places USING GIN (name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS places_text_search_gin ON geo_places USING GIN (
    to_tsvector(
        'simple',
        coalesce(name, '') || ' ' || coalesce(description, '') || ' ' ||
        coalesce(category, '')
    )
);
CREATE INDEX IF NOT EXISTS places_name_search_gin ON geo_places USING GIN (
    to_tsvector('simple', coalesce(name, ''))
);
CREATE INDEX IF NOT EXISTS knowledge_sources_geo_place_lookup_ix
ON knowledge_sources (tenant_id, (metadata->>'geo_place_id'))
WHERE status = 'active'
  AND (metadata->>'source' = 'geo_places'
       OR metadata->>'provider' = 'brave_search');
CREATE INDEX IF NOT EXISTS places_schedule_operation_gin
    ON geo_places USING GIN (schedule_operation jsonb_path_ops);
-- enrichment work queues ("what is left to do")
CREATE INDEX IF NOT EXISTS places_data_search_todo_ix ON geo_places (data_checked_at NULLS FIRST);
CREATE INDEX IF NOT EXISTS places_schedule_todo_ix    ON geo_places (schedule_checked_at NULLS FIRST);
CREATE INDEX IF NOT EXISTS places_no_image_ix         ON geo_places (id) WHERE image_url IS NULL;

COMMENT ON TABLE  geo_places IS 'Catholic churches in Vietnam, enriched from Brave Search and parish websites. tenant_id=global means shared catalogue.';
COMMENT ON COLUMN geo_places.tenant_id IS 'Owner tenant, or global = shared reference data visible to all tenants';
COMMENT ON COLUMN geo_places.geo_place_id IS 'Upsert key within a tenant (Google Places API New id)';
COMMENT ON COLUMN geo_places.schedule_operation IS 'Mass times as JSON: schedule[].days (mon..sun), times (HH:MM 24h), note';

-- ---------------------------------------------------------------------------
-- weather_data (cached weather by location)
-- [TENANT FIX] Added tenant_id, default 'global' (shared cache).
-- [FIX] ivfflat opclass added.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS weather_data (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL DEFAULT 'global',   -- [TENANT FIX]
    original_data     JSONB NOT NULL,        -- full source JSON (audit / re-extraction)
    location_name     TEXT NOT NULL,
    city              TEXT NOT NULL,
    country           TEXT,
    time_zone         TEXT,
    latitude          DECIMAL(9, 6) NOT NULL,
    longitude         DECIMAL(9, 6) NOT NULL,
    geog              GEOGRAPHY(Point, 4326) NOT NULL,       -- fast GPS lookups
    weather_embedding VECTOR(768)                            -- semantic weather queries
);

CREATE INDEX IF NOT EXISTS idx_weather_location_name ON weather_data (tenant_id, location_name);
CREATE INDEX IF NOT EXISTS idx_weather_city          ON weather_data (tenant_id, city);
CREATE INDEX IF NOT EXISTS idx_weather_geog          ON weather_data USING GIST (geog);
CREATE INDEX IF NOT EXISTS idx_weather_embedding
    ON weather_data USING ivfflat (weather_embedding vector_cosine_ops) WITH (lists = 100);


-- ============================================================================
-- 8. SYSTEM USERS (back-office staff)
-- [TENANT FIX] user_email and user_login were UNIQUE across ALL tenants, so two
-- tenants could not have an admin with the same email/login. Now unique per tenant.
-- (Login must therefore receive the tenant.) Redundant single-column indexes removed.
-- ============================================================================
CREATE TABLE IF NOT EXISTS system_users (
    id                    SERIAL PRIMARY KEY,
    tenant_id             VARCHAR(50) NOT NULL,
    auth_provider         VARCHAR(50) NOT NULL DEFAULT 'local',
    external_subject      TEXT,
    employee_code         TEXT,
    legal_entity_code     VARCHAR(100),
    is_active             BOOLEAN NOT NULL DEFAULT TRUE,
    activation_key        VARCHAR(64),
    avatar_url            TEXT,
    creation_time         BIGINT NOT NULL,
    custom_data           JSONB,
    display_name          TEXT NOT NULL,
    is_online             BOOLEAN DEFAULT FALSE,
    modification_time     BIGINT,
    registered_time       BIGINT DEFAULT 0,
    role                  INTEGER NOT NULL,
    status                INTEGER NOT NULL,
    user_email            TEXT NOT NULL,
    user_login            TEXT NOT NULL,
    user_pass             TEXT,
    access_profile_fields TEXT[],
    action_logs           TEXT[],
    in_groups             TEXT[],
    business_unit         TEXT,
    created_at            TIMESTAMPTZ DEFAULT NOW(),
    updated_at            TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_system_users_tenant_email UNIQUE (tenant_id, user_email),   -- [TENANT FIX]
    CONSTRAINT uq_system_users_tenant_login UNIQUE (tenant_id, user_login),   -- [TENANT FIX]
    CONSTRAINT check_display_name_not_empty CHECK (display_name <> ''),
    CONSTRAINT check_user_email_not_empty   CHECK (user_email <> ''),
    CONSTRAINT check_user_login_not_empty   CHECK (user_login <> ''),
    CONSTRAINT check_user_password_by_provider CHECK (
        (auth_provider = 'local' AND user_pass IS NOT NULL AND user_pass <> '')
        OR (auth_provider <> 'local' AND external_subject IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_system_users_custom_data
    ON system_users USING GIN (custom_data jsonb_path_ops);
CREATE UNIQUE INDEX IF NOT EXISTS idx_system_users_external_subject
    ON system_users (tenant_id, auth_provider, external_subject)
    WHERE external_subject IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_system_users_tenant_id
    ON system_users (tenant_id, id);


-- Global authorization registry. The legacy numeric role remains on
-- system_users for compatibility; these tables are the canonical RBAC model.
CREATE TABLE IF NOT EXISTS enterprise_roles (
    code              INTEGER PRIMARY KEY,
    name              VARCHAR(100) NOT NULL UNIQUE,
    description       TEXT,
    is_system_role    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS enterprise_permissions (
    code              VARCHAR(120) PRIMARY KEY,
    data_entity       VARCHAR(80) NOT NULL,
    action            VARCHAR(20) NOT NULL,
    description       TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (data_entity, action),
    CHECK (action IN ('view', 'manage', 'approve', 'export'))
);

CREATE TABLE IF NOT EXISTS enterprise_role_permissions (
    role_code         INTEGER NOT NULL REFERENCES enterprise_roles (code) ON DELETE CASCADE,
    permission_code   VARCHAR(120) NOT NULL REFERENCES enterprise_permissions (code) ON DELETE CASCADE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (role_code, permission_code)
);

CREATE TABLE IF NOT EXISTS enterprise_user_roles (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    user_id           INTEGER NOT NULL,
    role_code         INTEGER NOT NULL REFERENCES enterprise_roles (code),
    is_primary        BOOLEAN NOT NULL DEFAULT TRUE,
    assigned_by       TEXT,
    valid_from        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until       TIMESTAMPTZ,
    revoked_at        TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, user_id, role_code),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
        REFERENCES system_users (tenant_id, id) ON DELETE CASCADE,
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK (revoked_at IS NULL OR revoked_at >= valid_from)
);

CREATE TABLE IF NOT EXISTS enterprise_user_permissions (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    user_id           INTEGER NOT NULL,
    permission_code   VARCHAR(120) NOT NULL REFERENCES enterprise_permissions (code),
    allowed           BOOLEAN NOT NULL,
    granted_by        TEXT,
    valid_from        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until       TIMESTAMPTZ,
    revoked_at        TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, user_id, permission_code),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
        REFERENCES system_users (tenant_id, id) ON DELETE CASCADE,
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK (revoked_at IS NULL OR revoked_at >= valid_from)
);

CREATE INDEX IF NOT EXISTS idx_enterprise_user_roles_active
    ON enterprise_user_roles (tenant_id, user_id, role_code, valid_from)
    WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_enterprise_user_permissions_active
    ON enterprise_user_permissions (tenant_id, user_id, permission_code, valid_from)
    WHERE revoked_at IS NULL;

INSERT INTO enterprise_roles (code, name, description)
VALUES
    (1000, 'Super Admin', 'Full platform and security administration'),
    (900, 'CEO / Executive', 'Executive tenant-wide decision access'),
    (700, 'Business Director', 'Business leadership and operational access'),
    (600, 'Sales', 'Sales and customer access'),
    (550, 'PR, Branding & Marketing', 'Marketing and public content access'),
    (500, 'HR', 'Human resources and workforce access'),
    (450, 'IT & Security', 'Infrastructure and security administration'),
    (400, 'Finance', 'Financial and investment access'),
    (350, 'Accounting', 'Accounting and reconciliation access'),
    (300, 'Legal & Compliance', 'Legal review and compliance access'),
    (250, 'Office Administration', 'Office administration access'),
    (200, 'Business Partner', 'Scoped partner access')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name,
                                description = EXCLUDED.description,
                                is_system_role = TRUE;

INSERT INTO enterprise_permissions (code, data_entity, action, description)
SELECT
    entity.data_entity || ':' || permitted_action.action,
    entity.data_entity,
    permitted_action.action,
    'Enterprise ' || permitted_action.action || ' access for ' || entity.data_entity
FROM (
    VALUES
        ('enterprise-chat'), ('work-runs'), ('overview'), ('executive-brief'),
        ('investment-pipeline'), ('project-performance'), ('legal-entities'),
        ('projects'), ('units'), ('opportunities'), ('metrics'),
        ('knowledge-sources'), ('customer-profiles'), ('surveys'),
        ('audit-events'), ('user-management')
) AS entity(data_entity)
CROSS JOIN (
    VALUES ('view'), ('manage'), ('approve'), ('export')
) AS permitted_action(action)
ON CONFLICT (code) DO UPDATE SET
    data_entity = EXCLUDED.data_entity,
    action = EXCLUDED.action;

-- Backfill existing legacy users during schema re-application. Fresh installs
-- populate this again after seeding system_users.
INSERT INTO enterprise_user_roles (
    tenant_id, user_id, role_code, is_primary, assigned_by
)
SELECT tenant_id, id, role, TRUE, 'schema-migration'
FROM system_users
WHERE role IN (1000, 900, 700, 600, 550, 500, 450, 400, 350, 300, 250, 200)
ON CONFLICT (tenant_id, user_id, role_code) DO UPDATE SET
    is_primary = TRUE,
    valid_from = CASE
        WHEN enterprise_user_roles.revoked_at IS NULL
            THEN enterprise_user_roles.valid_from
        ELSE NOW()
    END,
    valid_until = NULL,
    revoked_at = NULL,
    updated_at = NOW();

WITH role_defaults (role_code, view_entities, manage_entities) AS (
    VALUES
        (1000, ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','legal-entities','projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys','audit-events','user-management']::text[], ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','legal-entities','projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys','audit-events','user-management']::text[]),
        (900, ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','legal-entities','projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys','audit-events','user-management']::text[], ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','legal-entities','projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys','audit-events','user-management']::text[]),
        (700, ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys','audit-events']::text[], ARRAY['projects','units','opportunities','metrics','knowledge-sources','customer-profiles','surveys']::text[]),
        (600, ARRAY['enterprise-chat','work-runs','overview','executive-brief','project-performance','projects','units','metrics','knowledge-sources','customer-profiles','surveys']::text[], ARRAY['projects','units','customer-profiles']::text[]),
        (550, ARRAY['enterprise-chat','overview','project-performance','projects','metrics','knowledge-sources','customer-profiles','surveys']::text[], ARRAY[]::text[]),
        (500, ARRAY['enterprise-chat','work-runs','overview','knowledge-sources','surveys','audit-events','user-management']::text[], ARRAY['user-management']::text[]),
        (450, ARRAY['work-runs','overview','audit-events','user-management']::text[], ARRAY['user-management']::text[]),
        (400, ARRAY['enterprise-chat','overview','executive-brief','investment-pipeline','project-performance','projects','opportunities','metrics','knowledge-sources','audit-events']::text[], ARRAY['metrics']::text[]),
        (350, ARRAY['overview','project-performance','projects','units','opportunities','metrics','knowledge-sources','audit-events']::text[], ARRAY[]::text[]),
        (300, ARRAY['enterprise-chat','work-runs','overview','executive-brief','investment-pipeline','project-performance','legal-entities','projects','units','opportunities','knowledge-sources','audit-events']::text[], ARRAY['legal-entities','knowledge-sources']::text[]),
        (250, ARRAY['overview','projects','units','knowledge-sources','surveys']::text[], ARRAY[]::text[]),
        (200, ARRAY['enterprise-chat','project-performance','projects','units','opportunities','knowledge-sources','surveys']::text[], ARRAY[]::text[])
),
grants AS (
    SELECT role_code, data_entity, 'view'::text AS action
    FROM role_defaults
    CROSS JOIN LATERAL unnest(view_entities) AS data_entity
    UNION ALL
    SELECT role_code, data_entity, 'manage'::text AS action
    FROM role_defaults
    CROSS JOIN LATERAL unnest(manage_entities) AS data_entity
    UNION ALL
    SELECT role_code, 'knowledge-sources'::text, 'approve'::text
    FROM role_defaults
    WHERE role_code IN (1000, 900, 700, 300)
    UNION ALL
    SELECT role_code, data_entity, 'export'::text
    FROM role_defaults
    CROSS JOIN LATERAL unnest(view_entities) AS data_entity
    WHERE role_code IN (1000, 900, 700, 400, 300)
)
INSERT INTO enterprise_role_permissions (role_code, permission_code)
SELECT grants.role_code, permissions.code
FROM grants
JOIN enterprise_permissions AS permissions
  ON permissions.data_entity = grants.data_entity
 AND permissions.action = grants.action
ON CONFLICT DO NOTHING;


-- ============================================================================
-- 9. [NEW] PERSONA-AS-VECTOR
--    All FKs are composite (tenant_id, x). Participant key = (tenant_id, user_id).
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 9.1 persona_schemas: data dictionary for the vector (versioned).
--     Coordinate order, meaning, units and normalization live here so a bare
--     array of numbers is never ambiguous.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_schemas (
    id              UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id       VARCHAR(50) NOT NULL,
    domain          VARCHAR(50) NOT NULL,                 -- e.g. 'parish_life', 'pilgrimage'
    version         INT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'retired')),
    -- ordered array: [{"idx":0,"code":"V","name":"...","definition":"...","unit":"...",
    --   "normalization":"...","direction":"higher_is_closer","requires_consent_scope":"..."}]
    dimensions      JSONB NOT NULL CHECK (jsonb_typeof(dimensions) = 'array'),
    -- {"metric":"weighted_euclidean","weights":[...],"d_max":1.0}
    distance_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, domain, version),
    UNIQUE (tenant_id, id)
);

-- ---------------------------------------------------------------------------
-- 9.2 persona_consents: append-only opt-in ledger.
--     Separate scopes: joining the journey, each data source, each interaction type.
--     Current state = latest row per scope (view below).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_consents (
    id             UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id      VARCHAR(50) NOT NULL,
    user_id        VARCHAR(255) NOT NULL,
    cdp_profile_id VARCHAR(50),
    scope_type     TEXT NOT NULL CHECK (scope_type IN ('journey', 'data_source', 'interaction')),
    scope_key      TEXT NOT NULL,                  -- e.g. 'chat_text', 'location', 'mass_reminder'
    purpose        TEXT NOT NULL,
    channel        VARCHAR(50),
    status         TEXT NOT NULL CHECK (status IN ('granted', 'declined', 'withdrawn', 'expired')),
    notice_version TEXT NOT NULL,
    effective_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at     TIMESTAMPTZ,
    evidence_ref   TEXT,                           -- action id / policy version, NOT raw sensitive text
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id)
);

CREATE INDEX IF NOT EXISTS idx_persona_consents_lookup
    ON persona_consents (tenant_id, user_id, scope_type, scope_key, purpose, effective_at DESC);

-- security_invoker: the view honours the caller's RLS instead of the owner's
CREATE OR REPLACE VIEW persona_consents_current WITH (security_invoker = true) AS
SELECT DISTINCT ON (tenant_id, user_id, scope_type, scope_key, purpose) *
FROM persona_consents
ORDER BY tenant_id, user_id, scope_type, scope_key, purpose, effective_at DESC;

-- Call at EXECUTION time (right before sending), not only when a proposal is made.
CREATE OR REPLACE FUNCTION persona_has_consent(
    p_tenant VARCHAR, p_user VARCHAR, p_scope_type TEXT, p_scope_key TEXT, p_purpose TEXT
) RETURNS BOOLEAN
LANGUAGE sql STABLE AS $$
    SELECT COALESCE((
        SELECT status = 'granted' AND (expires_at IS NULL OR expires_at > NOW())
        FROM persona_consents_current
        WHERE tenant_id = p_tenant AND user_id = p_user
          AND scope_type = p_scope_type AND scope_key = p_scope_key AND purpose = p_purpose
    ), FALSE);
$$;

-- ---------------------------------------------------------------------------
-- 9.3 persona_goals: participant-confirmed goal + setpoint P* (versioned).
--     A change = a NEW version row, never an in-place edit.
--     Setpoint is a range per coordinate (point target: min = max).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_goals (
    id                       UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id                VARCHAR(50) NOT NULL,
    goal_key                 UUID NOT NULL,            -- stable across versions
    version                  INT NOT NULL DEFAULT 1,
    user_id                  VARCHAR(255) NOT NULL,
    cdp_profile_id           VARCHAR(50),
    schema_id                UUID NOT NULL,
    title                    TEXT NOT NULL,
    participant_words        TEXT,                     -- the person's own phrasing
    evidence_criteria        JSONB NOT NULL DEFAULT '{}'::jsonb,
    boundaries               JSONB NOT NULL DEFAULT '{}'::jsonb,
    setpoint_min             REAL[],
    setpoint_max             REAL[],
    dim_mask                 REAL[],                   -- weights/mask, 0 = not targeted
    status                   TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'confirmed', 'paused', 'completed', 'closed', 'superseded')),
    change_reason            TEXT,
    participant_confirmed_at TIMESTAMPTZ,
    review_at                TIMESTAMPTZ,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, goal_key, version),
    FOREIGN KEY (tenant_id, schema_id) REFERENCES persona_schemas (tenant_id, id),
    -- a goal cannot be active unless the participant confirmed it
    CHECK (status NOT IN ('confirmed', 'completed') OR participant_confirmed_at IS NOT NULL),
    CHECK (array_length(setpoint_min, 1) IS NOT DISTINCT FROM array_length(setpoint_max, 1))
);

CREATE INDEX IF NOT EXISTS idx_persona_goals_user ON persona_goals (tenant_id, user_id, status);

-- ---------------------------------------------------------------------------
-- 9.4 persona_evidence: provenance. Never keep only the latest vector.
--     Separates event / assessment / self-report / inference; records
--     MISSINGNESS instead of writing zeros ("silence is not zero").
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_evidence (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    user_id             VARCHAR(255) NOT NULL,
    goal_id             UUID,
    kind                TEXT NOT NULL CHECK (kind IN (
        'event', 'assessment', 'self_report', 'human_review',
        'model_inference', 'correction', 'missing')),
    source              TEXT NOT NULL,                 -- 'chat', 'transaction', 'form', 'coach' ...
    source_message_hash TEXT,
    source_txn_id       VARCHAR(50),
    dimension_code      TEXT,                          -- matches persona_schemas.dimensions[].code
    observed_value      REAL,
    rubric_version      TEXT,
    assessor            TEXT,
    consent_id          UUID,
    missing_reason      TEXT CHECK (missing_reason IS NULL OR missing_reason IN (
        'no_activity', 'logging_failure', 'offline', 'no_permission', 'declined', 'unknown')),
    event_time          TIMESTAMPTZ NOT NULL,                   -- when it happened
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),     -- when we learned of it
    valid_until         TIMESTAMPTZ,
    retracted_at        TIMESTAMPTZ,                            -- correction/withdrawal; keep the row
    payload             JSONB NOT NULL DEFAULT '{}'::jsonb,
    FOREIGN KEY (tenant_id, goal_id)    REFERENCES persona_goals (tenant_id, id),
    FOREIGN KEY (tenant_id, consent_id) REFERENCES persona_consents (tenant_id, id),
    -- only the message column is nulled when a message is deleted, never tenant_id
    FOREIGN KEY (tenant_id, source_message_hash)
        REFERENCES chat_messages (tenant_id, message_hash) ON DELETE SET NULL (source_message_hash),
    UNIQUE (tenant_id, user_id, source, source_message_hash, dimension_code)
);

CREATE INDEX IF NOT EXISTS idx_persona_evidence_user_time
    ON persona_evidence (tenant_id, user_id, event_time DESC);
CREATE INDEX IF NOT EXISTS idx_persona_evidence_goal ON persona_evidence (tenant_id, goal_id);

-- ---------------------------------------------------------------------------
-- 9.5 persona_states: time-versioned estimate P_t with uncertainty.
--     mean = interpretable coordinates (explain / decide);
--     persona_embedding = retrieval only (never used to judge the person).
--     evidence_ids is an array and cannot be an FK: validate in application code.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_states (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    user_id           VARCHAR(255) NOT NULL,
    cdp_profile_id    VARCHAR(50),
    goal_id           UUID,
    schema_id         UUID NOT NULL,
    model_version     TEXT NOT NULL,
    mean              REAL[] NOT NULL,           -- schema order
    variance          REAL[],                    -- per-dimension uncertainty
    covariance        JSONB,                     -- optional full matrix
    evidence_coverage REAL[],                    -- 0..1 per dimension; unknown != "close to goal"
    evidence_ids      UUID[] NOT NULL DEFAULT '{}',
    persona_embedding VECTOR(768),
    as_of             TIMESTAMPTZ NOT NULL,
    computed_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, goal_id)   REFERENCES persona_goals (tenant_id, id),
    FOREIGN KEY (tenant_id, schema_id) REFERENCES persona_schemas (tenant_id, id),
    CHECK (variance IS NULL OR array_length(variance, 1) = array_length(mean, 1)),
    CHECK (evidence_coverage IS NULL OR array_length(evidence_coverage, 1) = array_length(mean, 1))
);

CREATE INDEX IF NOT EXISTS idx_persona_states_user_time
    ON persona_states (tenant_id, user_id, as_of DESC);
CREATE INDEX IF NOT EXISTS idx_persona_states_embedding
    ON persona_states USING hnsw (persona_embedding vector_cosine_ops)
    WHERE persona_embedding IS NOT NULL;

CREATE OR REPLACE VIEW persona_states_current WITH (security_invoker = true) AS
SELECT DISTINCT ON (tenant_id, user_id, goal_id) *
FROM persona_states
ORDER BY tenant_id, user_id, goal_id, as_of DESC;

-- ---------------------------------------------------------------------------
-- 9.6 persona_gap_snapshots: derived TG / PAS / TV / PD (recomputable)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_gap_snapshots (
    id               UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id        VARCHAR(50) NOT NULL,
    state_id         UUID NOT NULL,
    goal_id          UUID NOT NULL,
    distance_version TEXT NOT NULL,
    dims_in_scope    TEXT[] NOT NULL,
    tg               REAL NOT NULL,              -- transformation gap
    pas              REAL,                       -- alignment = 1 - TG/Dmax
    tv               REAL,                       -- velocity (same goal + distance only)
    pd               REAL,                       -- drift vs previous state
    per_dim_gap      REAL[],                     -- decompose before acting
    is_reanalysis    BOOLEAN NOT NULL DEFAULT FALSE,   -- recomputed against a newer setpoint
    computed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (tenant_id, state_id) REFERENCES persona_states (tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, goal_id)  REFERENCES persona_goals (tenant_id, id),
    UNIQUE (tenant_id, state_id, goal_id, distance_version, dims_in_scope, is_reanalysis)
);

-- ---------------------------------------------------------------------------
-- 9.7 persona_contexts: situation, NOT identity. Must expire.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS persona_contexts (
    id            UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id     VARCHAR(50) NOT NULL,
    user_id       VARCHAR(255) NOT NULL,
    touchpoint_id VARCHAR(64),
    context_type  TEXT NOT NULL,                 -- 'availability','device','mobility','stage','budget' ...
    value         JSONB NOT NULL,
    source        TEXT NOT NULL DEFAULT 'self_report',
    consent_id    UUID,
    valid_from    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until   TIMESTAMPTZ NOT NULL,          -- no open-ended context
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (tenant_id, consent_id) REFERENCES persona_consents (tenant_id, id)
);

CREATE INDEX IF NOT EXISTS idx_persona_contexts_active
    ON persona_contexts (tenant_id, user_id, context_type, valid_until DESC);

-- ---------------------------------------------------------------------------
-- 9.8 recommendation_items: candidate catalogue for the Next Best Action.
--     "no_action", "ask_question" and "human_handoff" are real candidates.
--     ref_table/ref_id points at existing content (cannot be a real FK because
--     it is polymorphic): the referenced row must belong to the same tenant or
--     to 'global'; enforce in application code.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendation_items (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    action_kind       TEXT NOT NULL CHECK (action_kind IN (
        'explain', 'resource', 'place', 'practice', 'schedule_adjust',
        'ask_question', 'human_handoff', 'no_action')),
    ref_table         TEXT CHECK (ref_table IS NULL OR ref_table IN (
        'knowledge_sources', 'knowledge_chunks', 'geo_places',
        'real_estate_projects', 'real_estate_units')),
    ref_id            UUID,
    title             TEXT NOT NULL,
    target_dims       TEXT[] NOT NULL DEFAULT '{}',
    required_consents JSONB NOT NULL DEFAULT '[]'::jsonb,   -- [{"scope_type":..,"scope_key":..,"purpose":..}]
    preconditions     JSONB NOT NULL DEFAULT '{}'::jsonb,   -- domain, context, minimum evidence
    cooldown          INTERVAL,
    embedding         VECTOR(768),
    is_active         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id)
);

CREATE INDEX IF NOT EXISTS idx_reco_items_tenant_kind
    ON recommendation_items (tenant_id, action_kind) WHERE is_active;
CREATE INDEX IF NOT EXISTS idx_reco_items_embedding
    ON recommendation_items USING hnsw (embedding vector_cosine_ops) WHERE embedding IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 9.9 recommendation_decisions: why the bot acted (or chose not to).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendation_decisions (
    id               UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id        VARCHAR(50) NOT NULL,
    user_id          VARCHAR(255) NOT NULL,
    touchpoint_id    VARCHAR(64),
    state_id         UUID,
    goal_id          UUID,
    context_ids      UUID[] NOT NULL DEFAULT '{}',
    policy_version   TEXT NOT NULL,
    candidates       JSONB NOT NULL DEFAULT '[]'::jsonb,   -- [{item_id, score, excluded_by}]
    chosen_item_id   UUID,
    chosen_kind      TEXT,                                 -- denormalized; 'no_action' allowed
    propensity       NUMERIC(6, 5),                        -- P(this item) for uplift / off-policy eval
    is_exploration   BOOLEAN NOT NULL DEFAULT FALSE,
    experiment_arm   TEXT,
    guardrail_result TEXT NOT NULL DEFAULT 'allowed'
        CHECK (guardrail_result IN ('allowed', 'blocked', 'needs_review', 'ask_first')),
    guardrail_detail JSONB NOT NULL DEFAULT '{}'::jsonb,   -- WHICH condition failed
    proposed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    executed_at      TIMESTAMPTZ,
    execution_check  JSONB,                                -- consent/state/goal re-check at send time
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, state_id)       REFERENCES persona_states (tenant_id, id),
    FOREIGN KEY (tenant_id, goal_id)        REFERENCES persona_goals (tenant_id, id),
    FOREIGN KEY (tenant_id, chosen_item_id) REFERENCES recommendation_items (tenant_id, id)
);

CREATE INDEX IF NOT EXISTS idx_reco_decisions_user_time
    ON recommendation_decisions (tenant_id, user_id, proposed_at DESC);

-- ---------------------------------------------------------------------------
-- 9.10 recommendation_outcomes: feedback, including harm reports and corrections.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendation_outcomes (
    id                 UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id          VARCHAR(50) NOT NULL,
    decision_id        UUID NOT NULL,
    event_type         TEXT NOT NULL CHECK (event_type IN (
        'delivered', 'opened', 'clicked', 'accepted', 'completed',
        'dismissed', 'snoozed', 'opted_out', 'harm_report', 'correction')),
    occurred_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    participant_rating SMALLINT CHECK (participant_rating BETWEEN 1 AND 5),
    detail             JSONB NOT NULL DEFAULT '{}'::jsonb,
    FOREIGN KEY (tenant_id, decision_id)
        REFERENCES recommendation_decisions (tenant_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reco_outcomes_decision
    ON recommendation_outcomes (tenant_id, decision_id, occurred_at);


-- ============================================================================
-- 10. REAL ESTATE / INVESTMENT / EXECUTIVE OPERATIONS
-- Fresh-install domain model. Existing customer, chat, knowledge, consent and
-- recommendation tables remain the shared interaction and evidence layer.
-- ============================================================================

CREATE TABLE IF NOT EXISTS real_estate_projects (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    project_code          VARCHAR(100) NOT NULL,
    legal_entity_code     VARCHAR(100),
    name                  TEXT NOT NULL,
    project_type          VARCHAR(50),
    status                VARCHAR(30) NOT NULL DEFAULT 'draft',
    address               TEXT,
    district              TEXT,
    city                  TEXT,
    region_id             TEXT,
    latitude              NUMERIC(9, 6),
    longitude             NUMERIC(9, 6),
    geom                  GEOMETRY(Point, 4326),
    description           TEXT,
    attributes            JSONB NOT NULL DEFAULT '{}'::jsonb,
    sales_approval_status VARCHAR(30) NOT NULL DEFAULT 'draft',
    published_at          TIMESTAMPTZ,
    source_system         TEXT,
    source_record_id      TEXT,
    source_updated_at     TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, project_code),
    CHECK (
        (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL AND geom IS NOT NULL)
    ),
    FOREIGN KEY (tenant_id, legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    CHECK (status IN ('draft', 'planning', 'selling', 'under_review', 'completed', 'archived')),
    CHECK (sales_approval_status IN ('draft', 'pending_review', 'approved', 'suspended', 'withdrawn'))
);

CREATE INDEX IF NOT EXISTS idx_real_estate_projects_scope
    ON real_estate_projects (tenant_id, legal_entity_code, status, sales_approval_status);
CREATE INDEX IF NOT EXISTS idx_real_estate_projects_geom
    ON real_estate_projects USING GIST (geom);

CREATE TABLE IF NOT EXISTS real_estate_units (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    project_id        UUID NOT NULL,
    unit_code         VARCHAR(100) NOT NULL,
    block_code        VARCHAR(50),
    floor_number      INT,
    unit_type         VARCHAR(50),
    bedroom_count     SMALLINT,
    bathroom_count    SMALLINT,
    net_area_m2       NUMERIC(12, 2),
    gross_area_m2     NUMERIC(12, 2),
    orientation       TEXT,
    view_description  TEXT,
    address           TEXT,
    district          TEXT,
    city              TEXT,
    latitude          NUMERIC(9, 6),
    longitude         NUMERIC(9, 6),
    geom              GEOMETRY(Point, 4326),
    list_price        NUMERIC(18, 2),
    currency          VARCHAR(10) NOT NULL DEFAULT 'VND',
    price_version     INT NOT NULL DEFAULT 1,
    inventory_status  VARCHAR(30) NOT NULL DEFAULT 'draft',
    status_as_of      TIMESTAMPTZ NOT NULL,
    is_public         BOOLEAN NOT NULL DEFAULT FALSE,
    attributes        JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_system     TEXT,
    source_record_id  TEXT,
    source_updated_at TIMESTAMPTZ,
    version           INT NOT NULL DEFAULT 1,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, project_id, unit_code),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    CHECK (net_area_m2 IS NULL OR net_area_m2 > 0),
    CHECK (gross_area_m2 IS NULL OR gross_area_m2 > 0),
    CHECK (list_price IS NULL OR list_price >= 0),
    CHECK (price_version > 0 AND version > 0),
    CONSTRAINT real_estate_units_coordinates_check CHECK (
        (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL AND geom IS NOT NULL)
    ),
    CHECK (inventory_status IN (
        'draft', 'available', 'hold', 'reserved', 'booking',
        'contracted', 'sold', 'blocked', 'withdrawn'
    ))
);

ALTER TABLE real_estate_units
    ADD COLUMN IF NOT EXISTS address TEXT,
    ADD COLUMN IF NOT EXISTS district TEXT,
    ADD COLUMN IF NOT EXISTS city TEXT,
    ADD COLUMN IF NOT EXISTS latitude NUMERIC(9, 6),
    ADD COLUMN IF NOT EXISTS longitude NUMERIC(9, 6),
    ADD COLUMN IF NOT EXISTS geom GEOMETRY(Point, 4326);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'real_estate_units'::regclass
          AND conname = 'real_estate_units_coordinates_check'
    ) THEN
        ALTER TABLE real_estate_units
            ADD CONSTRAINT real_estate_units_coordinates_check CHECK (
                (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
                OR (
                    latitude IS NOT NULL
                    AND longitude IS NOT NULL
                    AND geom IS NOT NULL
                )
            );
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_real_estate_units_public
    ON real_estate_units (tenant_id, project_id, inventory_status, status_as_of)
    WHERE is_public;
CREATE INDEX IF NOT EXISTS idx_real_estate_units_code
    ON real_estate_units (tenant_id, unit_code);
CREATE INDEX IF NOT EXISTS idx_real_estate_units_inventory_count
    ON real_estate_units (tenant_id, inventory_status);
CREATE INDEX IF NOT EXISTS idx_real_estate_units_geom
    ON real_estate_units USING GIST (geom);

CREATE TABLE IF NOT EXISTS access_grants (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    principal_type        VARCHAR(20) NOT NULL DEFAULT 'user',
    principal_subject     TEXT NOT NULL,
    resource_type         VARCHAR(50) NOT NULL,
    resource_id           UUID,
    resource_key          TEXT,
    legal_entity_code VARCHAR(100),
    project_id            UUID,
    role                  VARCHAR(50) NOT NULL,
    permissions           TEXT[] NOT NULL,
    valid_from            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until           TIMESTAMPTZ,
    granted_by            TEXT,
    revoked_at            TIMESTAMPTZ,
    revoked_by            TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    CHECK (cardinality(permissions) > 0),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK (revoked_at IS NULL OR revoked_at >= valid_from)
);

ALTER TABLE access_grants
    ADD COLUMN IF NOT EXISTS revoked_by TEXT;
ALTER TABLE access_grants
    ADD COLUMN IF NOT EXISTS principal_type VARCHAR(20);
ALTER TABLE access_grants
    ADD COLUMN IF NOT EXISTS resource_key TEXT;
UPDATE access_grants
SET principal_type = CASE
    WHEN principal_subject LIKE 'role:%' THEN 'role'
    ELSE 'user'
END
WHERE principal_type IS NULL;
ALTER TABLE access_grants
    ALTER COLUMN principal_type SET DEFAULT 'user',
    ALTER COLUMN principal_type SET NOT NULL;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'access_grants_principal_type_chk'
          AND conrelid = 'access_grants'::regclass
    ) THEN
        ALTER TABLE access_grants
            ADD CONSTRAINT access_grants_principal_type_chk
            CHECK (principal_type IN ('user', 'role'));
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_access_grants_principal
    ON access_grants (
        tenant_id, principal_subject, resource_type, legal_entity_code, project_id, valid_from DESC
    );

CREATE TABLE IF NOT EXISTS ai_work_runs (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    work_type           VARCHAR(50) NOT NULL,
    resource_type       VARCHAR(50) NOT NULL,
    resource_id         UUID NOT NULL,
    external_run_id     TEXT,
    requested_by        TEXT NOT NULL,
    idempotency_key     TEXT,
    input_snapshot_hash TEXT NOT NULL,
    model_provider      TEXT,
    model_name          TEXT,
    prompt_version      TEXT,
    policy_version      TEXT,
    status              VARCHAR(30) NOT NULL DEFAULT 'queued',
    progress            SMALLINT NOT NULL DEFAULT 0,
    error_code          TEXT,
    error_detail        TEXT,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    CHECK (work_type IN (
        'investment_analysis', 'executive_brief', 'knowledge_ingestion', 'lead_handoff'
    )),
    CHECK (status IN (
        'queued', 'running', 'needs_input', 'ready_for_review',
        'failed', 'cancelled', 'completed', 'superseded'
    )),
    CHECK (progress BETWEEN 0 AND 100),
    CHECK (completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_ai_work_runs_idempotency
    ON ai_work_runs (tenant_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_ai_work_runs_external
    ON ai_work_runs (tenant_id, external_run_id)
    WHERE external_run_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_ai_work_runs_resource
    ON ai_work_runs (tenant_id, resource_type, resource_id, created_at DESC);

CREATE TABLE IF NOT EXISTS investment_opportunities (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    project_id          UUID,
    opportunity_code    VARCHAR(100) NOT NULL,
    legal_entity_code   VARCHAR(100) NOT NULL,
    name                TEXT NOT NULL,
    address             TEXT NOT NULL,
    latitude            NUMERIC(9, 6),
    longitude           NUMERIC(9, 6),
    geom                GEOMETRY(Point, 4326),
    land_area_m2        NUMERIC(14, 2),
    asking_price        NUMERIC(20, 2),
    currency            VARCHAR(10) NOT NULL DEFAULT 'VND',
    owner_subject       TEXT NOT NULL,
    owner_unit          TEXT NOT NULL,
    status              VARCHAR(30) NOT NULL DEFAULT 'new',
    verification_status VARCHAR(30) NOT NULL DEFAULT 'unverified',
    source_system       TEXT,
    source_record_id    TEXT,
    attributes          JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, opportunity_code),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    CHECK (
        (latitude IS NULL AND longitude IS NULL AND geom IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL AND geom IS NOT NULL)
    ),
    CHECK (land_area_m2 IS NULL OR land_area_m2 > 0),
    CHECK (asking_price IS NULL OR asking_price >= 0),
    CHECK (status IN (
        'new', 'screening', 'needs_input', 'ready_for_review',
        'rejected', 'approved', 'converted', 'archived'
    )),
    CHECK (verification_status IN (
        'unverified', 'partially_verified', 'verified', 'conflicting', 'stale'
    ))
);

CREATE INDEX IF NOT EXISTS idx_investment_opportunities_owner
    ON investment_opportunities (tenant_id, owner_subject, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_investment_opportunities_geom
    ON investment_opportunities USING GIST (geom);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'fk_knowledge_sources_legal_entity'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT fk_knowledge_sources_legal_entity
            FOREIGN KEY (tenant_id, legal_entity_code)
            REFERENCES legal_entities (tenant_id, legal_entity_code);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'system_users'::regclass
          AND conname = 'fk_system_users_legal_entity'
    ) THEN
        ALTER TABLE system_users
            ADD CONSTRAINT fk_system_users_legal_entity
            FOREIGN KEY (tenant_id, legal_entity_code)
            REFERENCES legal_entities (tenant_id, legal_entity_code);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'fk_knowledge_sources_project'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT fk_knowledge_sources_project
            FOREIGN KEY (tenant_id, project_id)
            REFERENCES real_estate_projects (tenant_id, id);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'fk_knowledge_sources_opportunity'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT fk_knowledge_sources_opportunity
            FOREIGN KEY (tenant_id, opportunity_id)
            REFERENCES investment_opportunities (tenant_id, id);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'transactional_context'::regclass
          AND conname = 'fk_transactional_context_project'
    ) THEN
        ALTER TABLE transactional_context
            ADD CONSTRAINT fk_transactional_context_project
            FOREIGN KEY (tenant_id, project_id)
            REFERENCES real_estate_projects (tenant_id, id);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'transactional_context'::regclass
          AND conname = 'fk_transactional_context_unit'
    ) THEN
        ALTER TABLE transactional_context
            ADD CONSTRAINT fk_transactional_context_unit
            FOREIGN KEY (tenant_id, unit_id)
            REFERENCES real_estate_units (tenant_id, id);
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS investment_scenarios (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    opportunity_id      UUID NOT NULL,
    scenario_code       VARCHAR(50) NOT NULL,
    version             INT NOT NULL DEFAULT 1,
    calculation_version TEXT NOT NULL,
    assumptions         JSONB NOT NULL,
    results             JSONB NOT NULL,
    currency            VARCHAR(10) NOT NULL DEFAULT 'VND',
    input_evidence_ids  UUID[] NOT NULL DEFAULT '{}',
    status              VARCHAR(30) NOT NULL DEFAULT 'draft',
    calculated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by          TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, opportunity_id, scenario_code, version),
    FOREIGN KEY (tenant_id, opportunity_id)
        REFERENCES investment_opportunities (tenant_id, id),
    CHECK (version > 0),
    CHECK (status IN ('draft', 'review', 'approved', 'rejected', 'superseded'))
);

CREATE TABLE IF NOT EXISTS investment_reports (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    opportunity_id      UUID NOT NULL,
    version             INT NOT NULL DEFAULT 1,
    analysis_run_id     UUID,
    status              VARCHAR(30) NOT NULL DEFAULT 'draft',
    title               TEXT NOT NULL,
    content             JSONB NOT NULL,
    citation_ids        UUID[] NOT NULL DEFAULT '{}',
    source_snapshot     JSONB NOT NULL DEFAULT '{}'::jsonb,
    quality_summary     JSONB NOT NULL DEFAULT '{}'::jsonb,
    generated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_by        TEXT,
    submitted_at       TIMESTAMPTZ,
    reviewed_by         TEXT,
    reviewed_at         TIMESTAMPTZ,
    approved_by         TEXT,
    approved_at         TIMESTAMPTZ,
    rejection_reason    TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, opportunity_id, version),
    FOREIGN KEY (tenant_id, opportunity_id)
        REFERENCES investment_opportunities (tenant_id, id),
    FOREIGN KEY (tenant_id, analysis_run_id)
        REFERENCES ai_work_runs (tenant_id, id),
    CHECK (version > 0),
    CHECK (status IN ('draft', 'ready_for_review', 'approved', 'rejected', 'superseded')),
    CHECK (status <> 'approved' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS business_metric_definitions (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    metric_code           VARCHAR(100) NOT NULL,
    name                  TEXT NOT NULL,
    category              VARCHAR(50),
    unit                  VARCHAR(30),
    direction             VARCHAR(20),
    aggregation_rule      JSONB NOT NULL,
    freshness_sla_minutes INT,
    owner_unit            TEXT,
    source_systems        TEXT[] NOT NULL DEFAULT '{}',
    status                VARCHAR(20) NOT NULL DEFAULT 'active',
    version               INT NOT NULL DEFAULT 1,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, metric_code, version),
    CHECK (version > 0),
    CHECK (freshness_sla_minutes IS NULL OR freshness_sla_minutes > 0),
    CHECK (status IN ('draft', 'active', 'retired')),
    CHECK (direction IS NULL OR direction IN ('higher', 'lower', 'target', 'none'))
);

CREATE TABLE IF NOT EXISTS business_metric_values (
    id                    UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id             VARCHAR(50) NOT NULL,
    metric_definition_id  UUID NOT NULL,
    period_type           VARCHAR(20) NOT NULL,
    period_start          DATE NOT NULL,
    period_end            DATE NOT NULL,
    legal_entity_code     VARCHAR(100),
    project_id            UUID,
    value                 NUMERIC(20, 6),
    target_value          NUMERIC(20, 6),
    previous_value        NUMERIC(20, 6),
    unit                  VARCHAR(30),
    currency              VARCHAR(10),
    data_status           VARCHAR(20) NOT NULL,
    quality_status        VARCHAR(20) NOT NULL,
    as_of                 TIMESTAMPTZ NOT NULL,
    source_system         TEXT NOT NULL,
    source_record_id      TEXT NOT NULL,
    source_updated_at     TIMESTAMPTZ NOT NULL,
    ingested_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    snapshot_version      INT NOT NULL DEFAULT 1,
    lineage               JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (tenant_id, id),
    UNIQUE NULLS NOT DISTINCT (
        tenant_id, metric_definition_id, period_type, period_start, period_end,
        legal_entity_code, project_id, source_system, source_record_id, snapshot_version
    ),
    FOREIGN KEY (tenant_id, metric_definition_id)
        REFERENCES business_metric_definitions (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    CHECK (period_end >= period_start),
    CHECK (snapshot_version > 0),
    CHECK (data_status IN ('final', 'provisional', 'forecast', 'missing', 'restated')),
    CHECK (quality_status IN ('fresh', 'stale', 'partial', 'conflict', 'failed'))
);

CREATE INDEX IF NOT EXISTS idx_business_metric_values_scope
    ON business_metric_values (
        tenant_id, legal_entity_code, project_id, period_start DESC, as_of DESC
    );
CREATE INDEX IF NOT EXISTS idx_business_metric_values_latest
    ON business_metric_values (
        tenant_id, metric_definition_id, project_id, source_system,
        snapshot_version DESC, source_updated_at DESC
    );

CREATE TABLE IF NOT EXISTS executive_briefs (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    brief_date          DATE NOT NULL,
    audience_role       VARCHAR(100) NOT NULL,
    legal_entity_code   VARCHAR(100),
    project_id          UUID,
    version             INT NOT NULL DEFAULT 1,
    status              VARCHAR(30) NOT NULL DEFAULT 'generating',
    title               TEXT NOT NULL,
    content             JSONB NOT NULL,
    source_snapshot     JSONB NOT NULL,
    quality_summary     JSONB NOT NULL,
    generated_by_run_id UUID,
    generated_at        TIMESTAMPTZ,
    reviewed_by         TEXT,
    reviewed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE NULLS NOT DISTINCT (
        tenant_id, brief_date, audience_role, legal_entity_code, project_id, version
    ),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, legal_entity_code)
        REFERENCES legal_entities (tenant_id, legal_entity_code),
    FOREIGN KEY (tenant_id, generated_by_run_id)
        REFERENCES ai_work_runs (tenant_id, id),
    CHECK (version > 0),
    CHECK (status IN ('generating', 'ready', 'published', 'failed', 'superseded'))
);

CREATE TABLE IF NOT EXISTS management_actions (
    id                  UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id           VARCHAR(50) NOT NULL,
    brief_id            UUID,
    project_id          UUID,
    metric_value_id     UUID,
    title               TEXT NOT NULL,
    description         TEXT,
    owner_subject       TEXT NOT NULL,
    owner_unit          TEXT,
    priority            VARCHAR(20) NOT NULL DEFAULT 'medium',
    status              VARCHAR(30) NOT NULL DEFAULT 'open',
    due_at              TIMESTAMPTZ,
    source_ref          JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by          TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at         TIMESTAMPTZ,
    resolution          TEXT,
    external_system     TEXT,
    external_task_id    TEXT,
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, brief_id)
        REFERENCES executive_briefs (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, metric_value_id)
        REFERENCES business_metric_values (tenant_id, id),
    CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    CHECK (status IN ('open', 'assigned', 'in_progress', 'blocked', 'resolved', 'cancelled')),
    CHECK (status <> 'resolved' OR (resolved_at IS NOT NULL AND resolution IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS sales_leads (
    id                     UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id              VARCHAR(50) NOT NULL,
    cdp_profile_id         VARCHAR(50),
    visitor_id             VARCHAR(255),
    chat_session_id        VARCHAR(64),
    project_id             UUID,
    unit_id                UUID,
    source_channel         VARCHAR(50) NOT NULL,
    source_campaign        TEXT,
    requirements           JSONB NOT NULL DEFAULT '{}'::jsonb,
    budget_band            TEXT,
    preferred_contact_time TEXT,
    status                 VARCHAR(30) NOT NULL DEFAULT 'new',
    qualification_status   VARCHAR(30),
    assigned_owner_subject TEXT,
    assigned_team          TEXT,
    consent_id             UUID,
    duplicate_group_id     UUID,
    duplicate_status       VARCHAR(30) NOT NULL DEFAULT 'unchecked',
    first_response_at      TIMESTAMPTZ,
    handoff_at             TIMESTAMPTZ,
    accepted_at            TIMESTAMPTZ,
    closed_at              TIMESTAMPTZ,
    close_reason           TEXT,
    source_record_id       TEXT,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, cdp_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES real_estate_projects (tenant_id, id),
    FOREIGN KEY (tenant_id, unit_id)
        REFERENCES real_estate_units (tenant_id, id),
    FOREIGN KEY (tenant_id, consent_id)
        REFERENCES persona_consents (tenant_id, id),
    FOREIGN KEY (tenant_id, visitor_id, chat_session_id)
        REFERENCES chat_sessions (tenant_id, user_id, chat_session_id),
    CHECK (
        (visitor_id IS NULL AND chat_session_id IS NULL)
        OR (visitor_id IS NOT NULL AND chat_session_id IS NOT NULL)
    ),
    CHECK (status IN (
        'new', 'contacted', 'qualified', 'assigned', 'meeting',
        'viewing', 'proposal', 'won', 'lost', 'closed'
    )),
    CHECK (duplicate_status IN ('unchecked', 'unique', 'possible_duplicate', 'confirmed_duplicate'))
);

CREATE INDEX IF NOT EXISTS idx_sales_leads_assignment
    ON sales_leads (tenant_id, assigned_owner_subject, status, handoff_at DESC);
CREATE INDEX IF NOT EXISTS idx_sales_leads_project
    ON sales_leads (tenant_id, project_id, unit_id, status);
CREATE INDEX IF NOT EXISTS idx_sales_leads_duplicate
    ON sales_leads (tenant_id, duplicate_group_id, duplicate_status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_sales_leads_survey_response
    ON sales_leads (tenant_id, source_channel, source_record_id)
    WHERE source_channel = 'survey' AND source_record_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS domain_audit_events (
    id             UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id      VARCHAR(50) NOT NULL,
    actor_subject  TEXT NOT NULL,
    action         VARCHAR(100) NOT NULL,
    entity_type    VARCHAR(100) NOT NULL,
    entity_id      UUID NOT NULL,
    request_id     TEXT,
    work_run_id    UUID,
    before_hash    TEXT,
    after_hash     TEXT,
    detail         JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, work_run_id)
        REFERENCES ai_work_runs (tenant_id, id)
);

CREATE INDEX IF NOT EXISTS idx_domain_audit_events_entity
    ON domain_audit_events (tenant_id, entity_type, entity_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_domain_audit_events_actor
    ON domain_audit_events (tenant_id, actor_subject, occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_domain_audit_events_recent
    ON domain_audit_events (tenant_id, occurred_at DESC, id DESC);

-- ---------------------------------------------------------------------------
-- Customer survey management, immutable published versions and lead responses.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customer_surveys (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    code              VARCHAR(120) NOT NULL,
    name              VARCHAR(255) NOT NULL,
    description       TEXT,
    survey_type       VARCHAR(50) NOT NULL DEFAULT 'assessment',
    public_slug       VARCHAR(120),
    qr_enabled        BOOLEAN NOT NULL DEFAULT TRUE,
    qr_label          VARCHAR(255),
    status            VARCHAR(30) NOT NULL DEFAULT 'draft',
    current_version   INTEGER NOT NULL DEFAULT 0,
    draft_version_id  UUID,
    created_by        TEXT,
    updated_by        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, code),
    CHECK (btrim(code) <> ''),
    CHECK (btrim(name) <> ''),
    CHECK (survey_type IN ('assessment', 'business', 'customer', 'feedback', 'research')),
    CHECK (status IN ('draft', 'published', 'archived')),
    CHECK (current_version >= 0)
);

ALTER TABLE customer_surveys
    ADD COLUMN IF NOT EXISTS public_slug VARCHAR(120);
ALTER TABLE customer_surveys
    ADD COLUMN IF NOT EXISTS qr_enabled BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE customer_surveys
    ADD COLUMN IF NOT EXISTS qr_label VARCHAR(255);
UPDATE customer_surveys
SET public_slug = lower(code)
WHERE public_slug IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_surveys_public_slug
    ON customer_surveys (tenant_id, public_slug)
    WHERE public_slug IS NOT NULL;

CREATE TABLE IF NOT EXISTS customer_survey_versions (
    id                UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id         VARCHAR(50) NOT NULL,
    survey_id         UUID NOT NULL,
    version           INTEGER NOT NULL,
    status            VARCHAR(30) NOT NULL DEFAULT 'draft',
    markdown_content  TEXT NOT NULL,
    schema_json       JSONB NOT NULL,
    published_at      TIMESTAMPTZ,
    created_by        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, survey_id, id),
    UNIQUE (tenant_id, survey_id, version),
    FOREIGN KEY (tenant_id, survey_id)
        REFERENCES customer_surveys (tenant_id, id) ON DELETE CASCADE,
    CHECK (version > 0),
    CHECK (status IN ('draft', 'published', 'archived')),
    CHECK (
        (status = 'published' AND published_at IS NOT NULL)
        OR (status <> 'published' AND published_at IS NULL)
    ),
    CHECK (jsonb_typeof(schema_json) = 'object')
);

CREATE OR REPLACE FUNCTION protect_customer_survey_published_version()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'published'
       AND (
            NEW.status IS DISTINCT FROM OLD.status
            OR NEW.survey_id IS DISTINCT FROM OLD.survey_id
            OR NEW.version IS DISTINCT FROM OLD.version
            OR NEW.markdown_content IS DISTINCT FROM OLD.markdown_content
            OR NEW.schema_json IS DISTINCT FROM OLD.schema_json
            OR NEW.published_at IS DISTINCT FROM OLD.published_at
       ) THEN
        RAISE EXCEPTION 'Published survey versions are immutable'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'customer_survey_versions'::regclass
          AND tgname = 'customer_survey_versions_immutable'
          AND NOT tgisinternal
    ) THEN
        CREATE TRIGGER customer_survey_versions_immutable
        BEFORE UPDATE ON customer_survey_versions
        FOR EACH ROW EXECUTE FUNCTION protect_customer_survey_published_version();
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'customer_surveys'::regclass
          AND conname = 'customer_surveys_draft_version_fk'
    ) THEN
        ALTER TABLE customer_surveys
            ADD CONSTRAINT customer_surveys_draft_version_fk
            FOREIGN KEY (tenant_id, draft_version_id)
            REFERENCES customer_survey_versions (tenant_id, id)
            ON DELETE SET NULL
            DEFERRABLE INITIALLY DEFERRED;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS customer_survey_responses (
    id                     UUID PRIMARY KEY DEFAULT uuidv7(),
    tenant_id              VARCHAR(50) NOT NULL,
    survey_id              UUID NOT NULL,
    survey_version_id      UUID NOT NULL,
    response_code          VARCHAR(100) NOT NULL,
    customer_profile_id    VARCHAR(50),
    respondent_name        VARCHAR(255),
    respondent_email       VARCHAR(255),
    respondent_phone       VARCHAR(100),
    answers_jsonb          JSONB NOT NULL DEFAULT '{}'::jsonb,
    status                 VARCHAR(30) NOT NULL DEFAULT 'in_progress',
    started_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_at           TIMESTAMPTZ,
    source                 VARCHAR(50),
    metadata_jsonb         JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, response_code),
    UNIQUE (tenant_id, survey_version_id, id),
    FOREIGN KEY (tenant_id, survey_id)
        REFERENCES customer_surveys (tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, survey_id, survey_version_id)
        REFERENCES customer_survey_versions (tenant_id, survey_id, id)
        ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, customer_profile_id)
        REFERENCES customer_profile (tenant_id, cdp_profile_id),
    CHECK (status IN ('in_progress', 'submitted', 'abandoned')),
    CHECK (
        (status = 'submitted' AND submitted_at IS NOT NULL)
        OR (status <> 'submitted' AND submitted_at IS NULL)
    ),
    CHECK (jsonb_typeof(answers_jsonb) = 'object'),
    CHECK (jsonb_typeof(metadata_jsonb) = 'object')
);

CREATE INDEX IF NOT EXISTS idx_customer_surveys_tenant_status
    ON customer_surveys (tenant_id, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_customer_survey_versions_survey
    ON customer_survey_versions (tenant_id, survey_id, version);
CREATE INDEX IF NOT EXISTS idx_customer_survey_responses_survey
    ON customer_survey_responses (tenant_id, survey_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_customer_survey_responses_tenant
    ON customer_survey_responses (tenant_id, status, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_customer_survey_responses_answers
    ON customer_survey_responses USING GIN (answers_jsonb);

-- The public chat surface must query these views. They contain no private
-- inventory, internal documents, investment opportunities or executive data.
CREATE OR REPLACE VIEW public_real_estate_projects
WITH (security_invoker = true) AS
SELECT
    tenant_id, id, project_code, name, project_type, status, address,
    district, city, region_id, latitude, longitude, description,
    published_at, source_system, source_updated_at, attributes
FROM real_estate_projects
WHERE sales_approval_status = 'approved'
  AND status IN ('planning', 'selling', 'under_review', 'completed');

CREATE OR REPLACE VIEW public_real_estate_units
WITH (security_invoker = true) AS
SELECT
    u.tenant_id, u.id, u.project_id, p.project_code, u.unit_code,
    u.block_code, u.floor_number, u.unit_type, u.bedroom_count,
    u.bathroom_count, u.net_area_m2, u.gross_area_m2, u.orientation,
    u.view_description, u.list_price, u.currency, u.price_version,
    u.inventory_status, u.status_as_of, u.source_updated_at, u.attributes,
    u.address, u.district, u.city, u.latitude, u.longitude
FROM real_estate_units AS u
JOIN public_real_estate_projects AS p
  ON p.tenant_id = u.tenant_id AND p.id = u.project_id
WHERE u.is_public
  AND u.inventory_status IN ('available', 'hold');

CREATE OR REPLACE VIEW public_project_knowledge
WITH (security_invoker = true) AS
SELECT
    ks.tenant_id,
    ks.project_id,
    kc.id AS chunk_id,
    ks.id AS source_id,
    ks.name AS source_name,
    ks.uri,
    ks.content_version,
    ks.effective_from,
    ks.effective_until,
    kc.chunk_sequence,
    kc.content,
    kc.metadata,
    kc.embedding,
    ks.visibility_scope,
    ks.approval_status,
    ks.opportunity_id,
    ks.legal_entity_code
FROM knowledge_sources AS ks
JOIN knowledge_chunks AS kc
  ON kc.tenant_id = ks.tenant_id AND kc.source_id = ks.id
WHERE ks.status = 'active'
  AND ks.is_current
  AND kc.retrievable
  AND ks.visibility_scope = 'public'
  AND ks.approval_status = 'approved'
  AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
  AND (ks.effective_until IS NULL OR ks.effective_until >= NOW());

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'knowledge_sources_tenant_nonempty_chk'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT knowledge_sources_tenant_nonempty_chk
            CHECK (btrim(tenant_id) <> '');
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_sources'::regclass
          AND conname = 'knowledge_sources_checksum_sha256_chk'
    ) THEN
        ALTER TABLE knowledge_sources
            ADD CONSTRAINT knowledge_sources_checksum_sha256_chk
            CHECK (
                checksum_sha256 IS NULL
                OR checksum_sha256 ~ '^[0-9a-fA-F]{64}$'
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_chunks'::regclass
          AND conname = 'knowledge_chunks_tenant_id_id_key'
    ) THEN
        ALTER TABLE knowledge_chunks
            ADD CONSTRAINT knowledge_chunks_tenant_id_id_key
            UNIQUE (tenant_id, id);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_chunks'::regclass
          AND conname = 'knowledge_chunks_source_sequence_key'
    ) THEN
        ALTER TABLE knowledge_chunks
            ADD CONSTRAINT knowledge_chunks_source_sequence_key
            UNIQUE NULLS NOT DISTINCT (tenant_id, source_id, chunk_sequence);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_chunks'::regclass
          AND conname = 'knowledge_chunks_content_not_blank_chk'
    ) THEN
        ALTER TABLE knowledge_chunks
            ADD CONSTRAINT knowledge_chunks_content_not_blank_chk
            CHECK (btrim(content) <> '');
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'knowledge_chunks'::regclass
          AND conname = 'knowledge_chunks_metadata_object_chk'
    ) THEN
        ALTER TABLE knowledge_chunks
            ADD CONSTRAINT knowledge_chunks_metadata_object_chk
            CHECK (metadata IS NULL OR jsonb_typeof(metadata) = 'object');
    END IF;
END
$$;


-- ============================================================================
-- 11. updated_at / last_updated TRIGGERS
-- ============================================================================
CREATE OR REPLACE FUNCTION sync_knowledge_chunk_retrievability()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    UPDATE knowledge_chunks
    SET retrievable = (
        NEW.is_current
        AND NEW.status = 'active'
        AND NEW.approval_status = 'approved'
    )
    WHERE tenant_id = NEW.tenant_id
      AND source_id = NEW.id;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_knowledge_sources_retrievability ON knowledge_sources;
CREATE TRIGGER trg_knowledge_sources_retrievability
    AFTER UPDATE OF
        status, approval_status, visibility_scope, is_current
    ON knowledge_sources
    FOR EACH ROW
    EXECUTE FUNCTION sync_knowledge_chunk_retrievability();

DROP TRIGGER IF EXISTS trg_chat_messages_timestamp ON chat_messages;
CREATE TRIGGER trg_chat_messages_timestamp          -- [FIX] uses set_last_updated()
    BEFORE UPDATE ON chat_messages
    FOR EACH ROW EXECUTE FUNCTION set_last_updated();

DROP TRIGGER IF EXISTS trg_chat_sessions_timestamp ON chat_sessions;
CREATE TRIGGER trg_chat_sessions_timestamp
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_places_timestamp ON geo_places;
CREATE TRIGGER trg_places_timestamp
    BEFORE UPDATE ON geo_places
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_data_connectors_timestamp ON connector_metadata.data_connectors;
CREATE TRIGGER trg_data_connectors_timestamp
    BEFORE UPDATE ON connector_metadata.data_connectors
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_connector_resources_timestamp ON connector_metadata.connector_resources;
CREATE TRIGGER trg_connector_resources_timestamp
    BEFORE UPDATE ON connector_metadata.connector_resources
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_connector_schedules_timestamp ON connector_metadata.connector_schedules;
CREATE TRIGGER trg_connector_schedules_timestamp
    BEFORE UPDATE ON connector_metadata.connector_schedules
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_connector_sync_runs_timestamp ON connector_metadata.connector_sync_runs;
CREATE TRIGGER trg_connector_sync_runs_timestamp
    BEFORE UPDATE ON connector_metadata.connector_sync_runs
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_connector_checkpoints_timestamp ON connector_metadata.connector_sync_checkpoints;
CREATE TRIGGER trg_connector_checkpoints_timestamp
    BEFORE UPDATE ON connector_metadata.connector_sync_checkpoints
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_system_users_timestamp ON system_users;
CREATE TRIGGER trg_system_users_timestamp
    BEFORE UPDATE ON system_users
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_conversational_context_timestamp ON conversational_context;
CREATE TRIGGER trg_conversational_context_timestamp
    BEFORE UPDATE ON conversational_context
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_persona_goals_timestamp ON persona_goals;
CREATE TRIGGER trg_persona_goals_timestamp
    BEFORE UPDATE ON persona_goals
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DROP TRIGGER IF EXISTS trg_reco_items_timestamp ON recommendation_items;
CREATE TRIGGER trg_reco_items_timestamp
    BEFORE UPDATE ON recommendation_items
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'legal_entities',
        'real_estate_projects',
        'real_estate_units',
        'ai_work_runs',
        'investment_opportunities',
        'business_metric_definitions',
        'management_actions',
        'sales_leads'
    ]
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_timestamp ON %I', table_name, table_name);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_timestamp BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION update_timestamp()',
            table_name, table_name
        );
    END LOOP;
END
$$;


-- ============================================================================
-- 12. ROW-LEVEL SECURITY (database-enforced tenant isolation)
-- ============================================================================
-- Composite keys stop cross-tenant REFERENCES; RLS stops cross-tenant READS caused
-- by a forgotten "WHERE tenant_id = ..." in application code.
--
-- Usage: the app runs, per transaction:   SET LOCAL app.tenant_id = 'acme';
-- RLS does not apply to superusers / BYPASSRLS roles. Production must connect
-- using a non-superuser app role and set app.tenant_id inside each transaction.
-- ============================================================================
CREATE OR REPLACE FUNCTION enable_tenant_rls(p_table REGCLASS, p_allow_global BOOLEAN DEFAULT FALSE)
RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', p_table);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', p_table);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %s', p_table);
    -- read: own tenant (plus shared 'global' rows when allowed); write: own tenant only
    EXECUTE format(
        'CREATE POLICY tenant_isolation ON %s '
        'USING (tenant_id = current_setting(''app.tenant_id'', true) %s) '
        'WITH CHECK (tenant_id = current_setting(''app.tenant_id'', true))',
        p_table,
        CASE WHEN p_allow_global THEN 'OR tenant_id = ''global''' ELSE '' END
    );
END;
$$;

-- Per-tenant tables. The application must set app.tenant_id for every
-- transaction. The API derives that value from the authenticated principal;
-- public Demo 3 uses a server-configured public tenant, never a request value.
SELECT enable_tenant_rls(t::regclass) FROM unnest(ARRAY[
  'legal_entities','customer_profile','customer_metrics','tenant_metrics_config','transactional_context',
  'page_index','chat_sessions','chat_messages','chat_message_embeddings',
  'conversational_context','touchpoints',
  'system_users','persona_schemas','persona_consents','persona_goals',
  'persona_evidence','persona_states','persona_gap_snapshots','persona_contexts',
  'recommendation_items','recommendation_decisions','recommendation_outcomes',
  'enterprise_user_roles','enterprise_user_permissions',
  'real_estate_projects','real_estate_units','access_grants','ai_work_runs',
  'investment_opportunities','investment_scenarios','investment_reports',
  'business_metric_definitions','business_metric_values','executive_briefs',
  'management_actions','sales_leads','domain_audit_events',
  'customer_surveys','customer_survey_versions','customer_survey_responses'
]::text[]) AS t;

-- Shared reference tables are readable in addition to the active tenant.
SELECT enable_tenant_rls('geo_places', TRUE);
SELECT enable_tenant_rls('weather_data', TRUE);
SELECT enable_tenant_rls('knowledge_sources', TRUE);
SELECT enable_tenant_rls('knowledge_chunks', TRUE);
SELECT enable_tenant_rls(t::regclass) FROM unnest(ARRAY[
  'connector_metadata.data_connectors',
  'connector_metadata.connector_resources',
  'connector_metadata.connector_resource_revisions',
  'connector_metadata.connector_schedules',
  'connector_metadata.connector_sync_runs',
  'connector_metadata.connector_sync_batches',
  'connector_metadata.connector_sync_checkpoints'
]::text[]) AS t;

-- Global knowledge is not an implicit read-all escape hatch. Only governed,
-- public, effective, active sources (and their chunks) may cross tenants.
DROP POLICY IF EXISTS tenant_isolation ON knowledge_sources;
CREATE POLICY tenant_isolation ON knowledge_sources
USING (
    tenant_id = current_setting('app.tenant_id', true)
    OR (
        tenant_id = 'global'
        AND status = 'active'
        AND is_current
        AND approval_status = 'approved'
        AND visibility_scope = 'public'
        AND (effective_from IS NULL OR effective_from <= NOW())
        AND (effective_until IS NULL OR effective_until >= NOW())
    )
)
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

DROP POLICY IF EXISTS tenant_isolation ON knowledge_chunks;
CREATE POLICY tenant_isolation ON knowledge_chunks
USING (
    tenant_id = current_setting('app.tenant_id', true)
    OR EXISTS (
        SELECT 1
        FROM knowledge_sources AS ks
        WHERE ks.tenant_id = 'global'
          AND ks.id = knowledge_chunks.source_id
          AND ks.status = 'active'
          AND ks.is_current
          AND ks.approval_status = 'approved'
          AND ks.visibility_scope = 'public'
          AND knowledge_chunks.retrievable
          AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
          AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
    )
)
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));

-- Prevent future application changes from accidentally exporting private data
-- through the public views. These checks also document the public contract.
DO $$
BEGIN
    IF to_regclass('public.public_real_estate_projects') IS NULL
       OR to_regclass('public.public_real_estate_units') IS NULL
       OR to_regclass('public.public_project_knowledge') IS NULL THEN
        RAISE EXCEPTION 'Public real-estate views were not created.';
    END IF;
END
$$;