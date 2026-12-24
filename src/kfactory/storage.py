"""SQLite 存储：连载合集（series）、分集大纲（episodes）与产出档案（projects）。"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
DB_PATH = Path("data/factory.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS series (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    domain TEXT NOT NULL DEFAULT '强化学习',
    tagline TEXT NOT NULL DEFAULT '',
    target_audience TEXT NOT NULL DEFAULT '理工科学生、程序员与 AI 学习者',
    terminology TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    series_id TEXT NOT NULL,
    ep_no INTEGER NOT NULL,
    title TEXT NOT NULL,
    core_concept TEXT NOT NULL DEFAULT '',
    intuition_analogy TEXT NOT NULL DEFAULT '',
    key_formula TEXT NOT NULL DEFAULT '',
    prerequisites TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'planned',
    project_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(series_id, ep_no),
    FOREIGN KEY(series_id) REFERENCES series(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL DEFAULT '',
    series_title TEXT NOT NULL DEFAULT '',
    episode_id INTEGER,
    ep_no INTEGER NOT NULL DEFAULT 1,
    total_eps INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    core_concept TEXT NOT NULL DEFAULT '',
    domain TEXT NOT NULL DEFAULT '强化学习',
    intuition_analogy TEXT NOT NULL DEFAULT '',
    aspect TEXT NOT NULL DEFAULT '16:9',
    card_count INTEGER NOT NULL DEFAULT 0,
    has_cards INTEGER NOT NULL DEFAULT 0,
    has_video INTEGER NOT NULL DEFAULT 0,
    video_duration REAL NOT NULL DEFAULT 0,
    mock INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def upsert_series(
    series_id: str,
    *,
    title: str,
    domain: str,
    tagline: str = "",
    target_audience: str = "理工科学生、程序员与 AI 学习者",
    terminology: dict | None = None,
    db_path: Path = DB_PATH,
) -> dict:
    ts = now_iso()
    with closing(connect(db_path)) as db:
        db.execute(
            """
            INSERT OR IGNORE INTO series (id, title, domain, tagline, target_audience, terminology, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                series_id,
                title.strip(),
                domain,
                tagline.strip(),
                target_audience.strip(),
                json.dumps(terminology or {}, ensure_ascii=False),
                ts,
            ),
        )
        db.commit()
        row = db.execute("SELECT * FROM series WHERE id = ? OR title = ?", (series_id, title.strip())).fetchone()
        return dict(row)


def add_episode(
    series_id: str,
    *,
    ep_no: int,
    title: str,
    core_concept: str = "",
    intuition_analogy: str = "",
    key_formula: str = "",
    prerequisites: str = "",
    db_path: Path = DB_PATH,
) -> dict | None:
    ts = now_iso()
    with closing(connect(db_path)) as db:
        cur = db.execute(
            """
            INSERT OR IGNORE INTO episodes
                (series_id, ep_no, title, core_concept, intuition_analogy, key_formula, prerequisites, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'planned', ?, ?)
            """,
            (
                series_id,
                ep_no,
                title.strip(),
                core_concept.strip(),
                intuition_analogy.strip(),
                key_formula.strip(),
                prerequisites.strip(),
                ts,
                ts,
            ),
        )
        db.commit()
        if cur.rowcount == 0:
            return None
        row = db.execute("SELECT * FROM episodes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row) if row else None


def list_series(db_path: Path = DB_PATH) -> list[dict]:
    with closing(connect(db_path)) as db:
        rows = db.execute("SELECT * FROM series ORDER BY created_at ASC").fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["terminology"] = json.loads(item.get("terminology") or "{}")
            eps = db.execute(
                "SELECT * FROM episodes WHERE series_id = ? ORDER BY ep_no ASC", (item["id"],)
            ).fetchall()
            item["episodes"] = [dict(e) for e in eps]
            item["total_eps"] = len(eps)
            item["done_eps"] = sum(1 for e in eps if e["status"] == "done")
            result.append(item)
        return result


def get_series(series_id: str, db_path: Path = DB_PATH) -> dict | None:
    for s in list_series(db_path):
        if s["id"] == series_id:
            return s
    return None


def get_episode_context(episode_id: int, db_path: Path = DB_PATH) -> dict | None:
    with closing(connect(db_path)) as db:
        ep = db.execute("SELECT * FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        if not ep:
            return None
        ser = db.execute("SELECT * FROM series WHERE id = ?", (ep["series_id"],)).fetchone()
        all_eps = db.execute(
            "SELECT * FROM episodes WHERE series_id = ? ORDER BY ep_no ASC", (ep["series_id"],)
        ).fetchall()
        prev_ep = next((dict(e) for e in all_eps if e["ep_no"] == ep["ep_no"] - 1), None)
        next_ep = next((dict(e) for e in all_eps if e["ep_no"] == ep["ep_no"] + 1), None)
        ser_dict = dict(ser)
        ser_dict["terminology"] = json.loads(ser_dict.get("terminology") or "{}")
        return {
            "series": ser_dict,
            "episode": dict(ep),
            "prev_episode": prev_ep,
            "next_episode": next_ep,
            "total_eps": len(all_eps),
        }


def update_episode(
    episode_id: int,
    *,
    title: str | None = None,
    core_concept: str | None = None,
    intuition_analogy: str | None = None,
    key_formula: str | None = None,
    prerequisites: str | None = None,
    db_path: Path = DB_PATH,
) -> dict | None:
    with closing(connect(db_path)) as db:
        row = db.execute("SELECT * FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        if not row:
            return None
        db.execute(
            """
            UPDATE episodes SET
                title = ?, core_concept = ?, intuition_analogy = ?, key_formula = ?, prerequisites = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                title.strip() if title is not None else row["title"],
                core_concept.strip() if core_concept is not None else row["core_concept"],
                intuition_analogy.strip() if intuition_analogy is not None else row["intuition_analogy"],
                key_formula.strip() if key_formula is not None else row["key_formula"],
                prerequisites.strip() if prerequisites is not None else row["prerequisites"],
                now_iso(),
                episode_id,
            ),
        )
        db.commit()
        updated = db.execute("SELECT * FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        return dict(updated)


def mark_episode_done(episode_id: int, project_id: str, db_path: Path = DB_PATH) -> None:
    with closing(connect(db_path)) as db:
        db.execute(
            "UPDATE episodes SET status = 'done', project_id = ?, updated_at = ? WHERE id = ?",
            (project_id, now_iso(), episode_id),
        )
        db.commit()


def delete_episode(episode_id: int, db_path: Path = DB_PATH) -> bool:
    with closing(connect(db_path)) as db:
        cur = db.execute("DELETE FROM episodes WHERE id = ?", (episode_id,))
        db.commit()
        return cur.rowcount > 0


def delete_series(series_id: str, db_path: Path = DB_PATH) -> bool:
    with closing(connect(db_path)) as db:
        cur = db.execute("DELETE FROM series WHERE id = ?", (series_id,))
        db.commit()
        return cur.rowcount > 0


def upsert_project(
    project_id: str,
    *,
    series_id: str,
    series_title: str,
    episode_id: int | None,
    ep_no: int,
    total_eps: int,
    title: str,
    core_concept: str,
    domain: str,
    intuition_analogy: str,
    aspect: str,
    card_count: int,
    has_cards: bool,
    has_video: bool,
    video_duration: float,
    mock: bool,
    db_path: Path = DB_PATH,
) -> dict:
    ts = now_iso()
    with closing(connect(db_path)) as db:
        db.execute(
            """
            INSERT INTO projects (
                id, series_id, series_title, episode_id, ep_no, total_eps, title, core_concept,
                domain, intuition_analogy, aspect, card_count, has_cards, has_video,
                video_duration, mock, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                core_concept=excluded.core_concept,
                intuition_analogy=excluded.intuition_analogy,
                aspect=excluded.aspect,
                card_count=excluded.card_count,
                has_cards=excluded.has_cards,
                has_video=excluded.has_video,
                video_duration=excluded.video_duration,
                mock=excluded.mock,
                updated_at=excluded.updated_at
            """,
            (
                project_id,
                series_id,
                series_title,
                episode_id,
                ep_no,
                total_eps,
                title,
                core_concept,
                domain,
                intuition_analogy,
                aspect,
                card_count,
                int(has_cards),
                int(has_video),
                round(video_duration, 2),
                int(mock),
                ts,
                ts,
            ),
        )
        db.commit()
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return dict(row)


def list_projects(db_path: Path = DB_PATH) -> list[dict]:
    with closing(connect(db_path)) as db:
        rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]


def delete_project_record(project_id: str, db_path: Path = DB_PATH) -> bool:
    with closing(connect(db_path)) as db:
        cur = db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        db.commit()
        return cur.rowcount > 0
