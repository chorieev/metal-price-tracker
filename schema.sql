CREATE TABLE IF NOT EXISTS prices (
    id          SERIAL PRIMARY KEY,
    code        TEXT NOT NULL,
    name        TEXT NOT NULL,
    price       NUMERIC(14, 4) NOT NULL,
    change      NUMERIC(14, 4),
    change_pct  NUMERIC(8, 4),
    currency    TEXT,
    unit        TEXT,
    source_url  TEXT,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_prices_code_time ON prices (code, fetched_at DESC);

-- Latest price per material
-- SELECT DISTINCT ON (code) * FROM prices ORDER BY code, fetched_at DESC;

-- Daily closing price (last fetch of each day, Tashkent time)
-- SELECT DISTINCT ON (code, day) code, day, price
-- FROM (SELECT *, (fetched_at AT TIME ZONE 'Asia/Tashkent')::date AS day FROM prices) t
-- ORDER BY code, day, fetched_at DESC;
