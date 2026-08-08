import os
from contextlib import contextmanager

import psycopg2

DATABASE_URL = os.environ["DATABASE_URL"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS workouts (
    id SERIAL PRIMARY KEY,
    start_time TIMESTAMPTZ NOT NULL,
    distance_meters DOUBLE PRECISION,
    duration_seconds INTEGER,
    sport VARCHAR(50) NOT NULL DEFAULT 'other',
    source VARCHAR(50) NOT NULL DEFAULT 'peanut',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (start_time, sport, distance_meters, duration_seconds)
);

CREATE TABLE IF NOT EXISTS blog_posts (
    id SERIAL PRIMARY KEY,
    workout_id INTEGER REFERENCES workouts(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    body_markdown TEXT NOT NULL,
    published BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def init_db() -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(SCHEMA)
            conn.commit()


@contextmanager
def get_conn():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()
