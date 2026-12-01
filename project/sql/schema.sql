###########################################
-- 1. CREATEING COMMODITIES REFERENCE TABLE


CREATE TABLE IF NOT EXISTS commodities (

    commodity_id SMALLINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    commodity_name VARCHAR(100)
        NOT NULL UNIQUE,

    source_series_id VARCHAR(30)
        NOT NULL UNIQUE,

    unit VARCHAR(30)
        NOT NULL,

    CONSTRAINT chk_commodity_name
        CHECK (LENGTH(TRIM(commodity_name)) > 0),

    CONSTRAINT chk_source_series_id
        CHECK (LENGTH(TRIM(source_series_id)) > 0),

    CONSTRAINT chk_commodity_unit
        CHECK (LENGTH(TRIM(unit)) > 0)

);


-- =====================================================
-- 2. CREATE COMMODITY PRICES TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS commodity_prices (

    price_id BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    commodity_id SMALLINT
        NOT NULL,

    observation_date DATE
        NOT NULL,

    price NUMERIC(18,6)
        NOT NULL,

    created_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP,


    -- Foreign key relationship

    CONSTRAINT fk_commodity
        FOREIGN KEY (commodity_id)
        REFERENCES commodities (commodity_id),


    -- Prevent duplicate commodity-date records

    CONSTRAINT uq_commodity_observation
        UNIQUE (commodity_id, observation_date)

);

-- 3. CREATE INDEX FOR DATE-BASED QUERIES

CREATE INDEX IF NOT EXISTS idx_commodity_prices_date
ON commodity_prices (observation_date);


-- =====================================================
-- 4. INSERT COMMODITY REFERENCE DATA
-- =====================================================

INSERT INTO commodities (
    commodity_name,
    source_series_id,
    unit
)
VALUES
    (
        'Brent Crude Oil',
        'DCOILBRENTEU',
        'USD/barrel'
    ),
    (
        'WTI Crude Oil',
        'DCOILWTICO',
        'USD/barrel'
    ),
    (
        'Henry Hub Natural Gas',
        'DHHNGSP',
        'USD/MMBtu'
    )

ON CONFLICT (source_series_id)
DO UPDATE SET
    commodity_name = EXCLUDED.commodity_name,
    unit = EXCLUDED.unit;


-- =====================================================
-- 5. VERIFY COMMODITY REFERENCE DATA
-- =====================================================

SELECT
    commodity_id,
    commodity_name,
    source_series_id,
    unit
FROM commodities
ORDER BY commodity_id;


-- =====================================================
-- 6. VERIFY TABLE CREATION
-- =====================================================

SELECT
    table_name
FROM information_schema.tables
WHERE table_schema = 'public'
AND table_name IN (
    'commodities',
    'commodity_prices'
)
ORDER BY table_name;
