import os
import re
import json
import logging
import urllib.error
import urllib.request
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from db import get_conn, init_db

API_KEY = os.environ.get("API_KEY", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
TRAVEL_BLOG_API_URL = os.environ.get("TRAVEL_BLOG_API_URL", "")
TRAVEL_BLOG_API_KEY = os.environ.get("TRAVEL_BLOG_API_KEY", "")
TRAVEL_BLOG_TIMEOUT_SECONDS = float(os.environ.get("TRAVEL_BLOG_TIMEOUT_SECONDS", "10"))

logger = logging.getLogger(__name__)

app = FastAPI(title="Peanut Workout API")


class WorkoutIn(BaseModel):
    startTime: int = Field(description="Unix timestamp (seconds)")
    distanceMeters: float | None = None
    durationSeconds: int | None = None
    sport: str = "other"
    source: str = "peanut"


class WorkoutOut(BaseModel):
    id: int
    startTime: int
    distanceMeters: float | None
    durationSeconds: int | None
    sport: str
    source: str
    blogPostId: int | None = None


class BlogPostOut(BaseModel):
    id: int
    title: str
    slug: str
    bodyMarkdown: str
    createdAt: str


def require_api_key(authorization: str | None = Header(default=None)) -> None:
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY is not configured")

    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")

    token = authorization.removeprefix("Bearer ").strip()
    if token != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.on_event("startup")
def startup() -> None:
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required")
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/workouts", response_model=WorkoutOut, dependencies=[Depends(require_api_key)])
def create_workout(workout: WorkoutIn) -> WorkoutOut:
    start_dt = datetime.fromtimestamp(workout.startTime, tz=timezone.utc)
    title = format_title(workout.sport, start_dt)
    slug = make_slug(workout.sport, start_dt)
    body = format_markdown(workout, start_dt)
    travel_blog_payload = {
        "title": title,
        "slug": slug,
        "summary": format_summary(workout, start_dt),
        "content": format_plain_text(workout, start_dt),
        "isPublished": True,
    }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO workouts (start_time, distance_meters, duration_seconds, sport, source)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (start_time, sport, distance_meters, duration_seconds)
                DO UPDATE SET source = EXCLUDED.source
                RETURNING id
                """,
                (
                    start_dt,
                    workout.distanceMeters,
                    workout.durationSeconds,
                    workout.sport,
                    workout.source,
                ),
            )
            workout_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO blog_posts (workout_id, title, slug, body_markdown, published)
                VALUES (%s, %s, %s, %s, TRUE)
                ON CONFLICT (slug)
                DO UPDATE SET
                    title = EXCLUDED.title,
                    body_markdown = EXCLUDED.body_markdown,
                    workout_id = EXCLUDED.workout_id
                RETURNING id
                """,
                (workout_id, title, slug, body),
            )
            blog_post_id = cur.fetchone()[0]
            conn.commit()

    publish_to_travel_blog(travel_blog_payload)

    return WorkoutOut(
        id=workout_id,
        startTime=workout.startTime,
        distanceMeters=workout.distanceMeters,
        durationSeconds=workout.durationSeconds,
        sport=workout.sport,
        source=workout.source,
        blogPostId=blog_post_id,
    )


@app.get("/api/workouts", response_model=list[WorkoutOut])
def list_workouts(limit: int = 20) -> list[WorkoutOut]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT w.id, EXTRACT(EPOCH FROM w.start_time)::bigint, w.distance_meters,
                       w.duration_seconds, w.sport, w.source, bp.id
                FROM workouts w
                LEFT JOIN blog_posts bp ON bp.workout_id = w.id
                ORDER BY w.start_time DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()

    return [
        WorkoutOut(
            id=row[0],
            startTime=int(row[1]),
            distanceMeters=row[2],
            durationSeconds=row[3],
            sport=row[4],
            source=row[5],
            blogPostId=row[6],
        )
        for row in rows
    ]


@app.get("/api/blog/posts", response_model=list[BlogPostOut])
def list_blog_posts(limit: int = 20) -> list[BlogPostOut]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, slug, body_markdown, created_at
                FROM blog_posts
                WHERE published = TRUE
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()

    return [
        BlogPostOut(
            id=row[0],
            title=row[1],
            slug=row[2],
            bodyMarkdown=row[3],
            createdAt=row[4].isoformat(),
        )
        for row in rows
    ]


def format_title(sport: str, start_dt: datetime) -> str:
    sport_label = sport.replace("_", " ").title()
    return f"{sport_label} on {start_dt.strftime('%b %d, %Y')}"


def make_slug(sport: str, start_dt: datetime) -> str:
    base = f"{sport}-{start_dt.strftime('%Y-%m-%d-%H%M%S')}"
    return re.sub(r"[^a-z0-9-]", "-", base.lower())


def format_markdown(workout: WorkoutIn, start_dt: datetime) -> str:
    lines = [
        f"# {format_title(workout.sport, start_dt)}",
        "",
        f"- **Sport:** {workout.sport}",
        f"- **Start:** {start_dt.isoformat()}",
    ]

    if workout.distanceMeters is not None:
        km = workout.distanceMeters / 1000.0
        lines.append(f"- **Distance:** {km:.2f} km")

    if workout.durationSeconds is not None:
        minutes, seconds = divmod(workout.durationSeconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            duration = f"{hours}:{minutes:02d}:{seconds:02d}"
        else:
            duration = f"{minutes}:{seconds:02d}"
        lines.append(f"- **Duration:** {duration}")

    lines.extend(["", "_Uploaded from Peanut._"])
    return "\n".join(lines)


def format_plain_text(workout: WorkoutIn, start_dt: datetime) -> str:
    lines = [
        format_title(workout.sport, start_dt),
        "",
        f"Sport: {workout.sport}",
        f"Start: {start_dt.isoformat()}",
    ]

    if workout.distanceMeters is not None:
        km = workout.distanceMeters / 1000.0
        lines.append(f"Distance: {km:.2f} km")

    if workout.durationSeconds is not None:
        lines.append(f"Duration: {format_duration(workout.durationSeconds)}")

    lines.extend(["", "Uploaded from Peanut."])
    return "\n".join(lines)


def format_summary(workout: WorkoutIn, start_dt: datetime) -> str:
    parts = [f"{workout.sport.replace('_', ' ')} workout"]

    if workout.distanceMeters is not None:
        km = workout.distanceMeters / 1000.0
        parts.append(f"{km:.2f} km")

    if workout.durationSeconds is not None:
        parts.append(format_duration(workout.durationSeconds))

    return f"{' - '.join(parts)} on {start_dt.strftime('%b %d, %Y')}."


def format_duration(duration_seconds: int) -> str:
    minutes, seconds = divmod(duration_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def publish_to_travel_blog(payload: dict[str, object]) -> None:
    if not TRAVEL_BLOG_API_URL:
        return

    if not TRAVEL_BLOG_API_KEY:
        logger.warning("TRAVEL_BLOG_API_URL is configured but TRAVEL_BLOG_API_KEY is missing")
        return

    request = urllib.request.Request(
        TRAVEL_BLOG_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TRAVEL_BLOG_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=TRAVEL_BLOG_TIMEOUT_SECONDS,
        ) as response:
            if response.status < 200 or response.status >= 300:
                logger.warning(
                    "TravelBlog publish failed with HTTP %s",
                    response.status,
                )
    except (urllib.error.URLError, TimeoutError) as exc:
        logger.warning("TravelBlog publish failed: %s", exc)
