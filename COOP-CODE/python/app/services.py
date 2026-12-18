from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import psycopg


def _utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _fmt_dt_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _normalize_spaces(text: str) -> str:
    return " ".join(text.split())


@dataclass
class HealthReport:
    postgres_version: str
    database: str
    user: str
    timezone: str
    tables: list[str]
    category_count: int
    item_count: int
    empty_category_count: int


@dataclass
class ImportSummary:
    mode: str
    categories_added: int = 0
    categories_existing: int = 0
    items_added: int = 0
    items_updated: int = 0
    items_unchanged: int = 0
    skipped_invalid: int = 0


@dataclass
class NormalizeSummary:
    dry_run: bool
    categories_updated: int = 0
    categories_conflicts: int = 0
    items_updated: int = 0
    items_conflicts: int = 0
    notes_cleared: int = 0


@dataclass
class CleanupSummary:
    dry_run: bool
    blank_notes_cleared: int = 0
    empty_categories_removed: int = 0


def check_health(conn: psycopg.Connection) -> HealthReport:
    with conn.cursor() as cur:
        cur.execute("SELECT version(), current_database(), current_user;")
        version, db_name, db_user = cur.fetchone()

        cur.execute("SHOW TIMEZONE;")
        tz_row = cur.fetchone()
        tz = tz_row[0] if tz_row else "unknown"

        cur.execute(
            """
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename;
            """
        )
        tables = [row[0] for row in cur.fetchall()]

        cat_count = 0
        item_count = 0
        empty_cat_count = 0
        if "categories" in tables and "favorite_items" in tables:
            cur.execute("SELECT COUNT(*) FROM categories;")
            cat_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM favorite_items;")
            item_count = cur.fetchone()[0]
            cur.execute(
                """
                SELECT COUNT(*)
                FROM categories c
                LEFT JOIN favorite_items f ON f.category_id = c.id
                WHERE f.id IS NULL;
                """
            )
            empty_cat_count = cur.fetchone()[0]

    return HealthReport(
        postgres_version=version,
        database=db_name,
        user=db_user,
        timezone=tz,
        tables=tables,
        category_count=cat_count,
        item_count=item_count,
        empty_category_count=empty_cat_count,
    )


def export_json(conn: psycopg.Connection, output_path: Path) -> tuple[Path, int, int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, created_at, updated_at
            FROM categories
            ORDER BY id ASC;
            """
        )
        cat_rows = cur.fetchall()

        cur.execute(
            """
            SELECT id, category_id, item_type, name, account_username, account_password, note, created_at, updated_at
            FROM favorite_items
            ORDER BY category_id ASC, id ASC;
            """
        )
        item_rows = cur.fetchall()

    items_by_cat: dict[int, list[dict[str, Any]]] = {}
    for item_id, cat_id, item_type, name, username, password, note, created_at, updated_at in item_rows:
        items_by_cat.setdefault(cat_id, []).append(
            {
                "id": item_id,
                "item_type": item_type,
                "name": name,
                "account_username": username,
                "account_password": password,
                "note": note,
                "created_at_utc": _fmt_dt_utc(created_at),
                "updated_at_utc": _fmt_dt_utc(updated_at),
            }
        )

    categories_payload: list[dict[str, Any]] = []
    for cat_id, name, created_at, updated_at in cat_rows:
        categories_payload.append(
            {
                "id": cat_id,
                "name": name,
                "created_at_utc": _fmt_dt_utc(created_at),
                "updated_at_utc": _fmt_dt_utc(updated_at),
                "items": items_by_cat.get(cat_id, []),
            }
        )

    payload = {
        "exported_at_utc": _utc_now_str(),
        "timezone": "UTC",
        "category_count": len(categories_payload),
        "item_count": len(item_rows),
        "categories": categories_payload,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output_path, len(categories_payload), len(item_rows)


def export_csv(conn: psycopg.Connection, output_path: Path) -> tuple[Path, int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.name, f.id, f.item_type, f.name, f.account_username, f.account_password,
                   f.note, f.created_at, f.updated_at
            FROM categories c
            LEFT JOIN favorite_items f ON f.category_id = c.id
            ORDER BY c.id ASC, f.id ASC NULLS LAST;
            """
        )
        rows = cur.fetchall()

    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "category_id",
                "category_name",
                "item_id",
                "item_type",
                "item_name",
                "account_username",
                "account_password",
                "item_note",
                "item_created_at_utc",
                "item_updated_at_utc",
            ]
        )
        for (
            cat_id,
            cat_name,
            item_id,
            item_type,
            item_name,
            username,
            password,
            note,
            created_at,
            updated_at,
        ) in rows:
            writer.writerow(
                [
                    cat_id,
                    cat_name,
                    "" if item_id is None else item_id,
                    "" if item_type is None else item_type,
                    "" if item_name is None else item_name,
                    "" if username is None else username,
                    "" if password is None else password,
                    "" if note is None else note,
                    "" if created_at is None else _fmt_dt_utc(created_at),
                    "" if updated_at is None else _fmt_dt_utc(updated_at),
                ]
            )

    return output_path, len(rows)


def _ensure_category(
    cur: psycopg.Cursor[Any], raw_name: str, summary: ImportSummary
) -> int | None:
    name = _normalize_spaces(raw_name)
    if not name:
        return None
    cur.execute(
        "SELECT id FROM categories WHERE LOWER(BTRIM(name)) = LOWER(%s);",
        (name,),
    )
    row = cur.fetchone()
    if row is not None:
        summary.categories_existing += 1
        return int(row[0])

    cur.execute(
        "INSERT INTO categories (name) VALUES (%s) RETURNING id;",
        (name,),
    )
    summary.categories_added += 1
    return int(cur.fetchone()[0])


def _upsert_item(
    cur: psycopg.Cursor[Any],
    category_id: int,
    raw_type: str | None,
    raw_name: str,
    raw_username: str | None,
    raw_password: str | None,
    raw_note: str | None,
    summary: ImportSummary,
) -> None:
    name = _normalize_spaces(raw_name)
    if not name:
        summary.skipped_invalid += 1
        return

    item_type = (raw_type or "note").strip().lower() or "note"
    if item_type not in {"note", "account"}:
        summary.skipped_invalid += 1
        return

    username: str | None = None
    password: str | None = None
    if item_type == "account":
        username = _normalize_spaces(raw_username or "")
        password = raw_password or ""
        if not username or not password:
            summary.skipped_invalid += 1
            return

    note: str | None = None
    if raw_note is not None:
        cleaned_note = raw_note.strip()
        if cleaned_note:
            note = cleaned_note

    cur.execute(
        """
        SELECT id, item_type, account_username, account_password, note
        FROM favorite_items
        WHERE category_id = %s AND LOWER(BTRIM(name)) = LOWER(%s);
        """,
        (category_id, name),
    )
    existing = cur.fetchone()
    if existing is None:
        cur.execute(
            """
            INSERT INTO favorite_items (
                category_id, item_type, name, account_username, account_password, note
            )
            VALUES (%s, %s, %s, %s, %s, %s);
            """,
            (category_id, item_type, name, username, password, note),
        )
        summary.items_added += 1
        return

    existing_id, existing_type, existing_u, existing_p, existing_note = existing
    new_note = note if note is not None else existing_note
    if (
        existing_type != item_type
        or existing_u != username
        or existing_p != password
        or existing_note != new_note
    ):
        cur.execute(
            """
            UPDATE favorite_items
            SET item_type = %s, account_username = %s, account_password = %s, note = %s
            WHERE id = %s;
            """,
            (item_type, username, password, new_note, existing_id),
        )
        summary.items_updated += 1
    else:
        summary.items_unchanged += 1


def import_json(
    conn: psycopg.Connection, input_path: Path, mode: str = "merge"
) -> ImportSummary:
    if mode not in {"merge", "replace"}:
        raise ValueError("Chế độ import phải là 'merge' hoặc 'replace'.")
    if not input_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp JSON: {input_path}")

    data = json.loads(input_path.read_text(encoding="utf-8-sig"))
    categories = data.get("categories")
    if not isinstance(categories, list):
        raise ValueError("Định dạng JSON không hợp lệ: thiếu danh sách 'categories'.")

    summary = ImportSummary(mode=mode)
    seen_cats: dict[str, int] = {}

    with conn.transaction():
        with conn.cursor() as cur:
            if mode == "replace":
                cur.execute("TRUNCATE TABLE favorite_items, categories RESTART IDENTITY CASCADE;")

            for cat_obj in categories:
                if not isinstance(cat_obj, dict):
                    summary.skipped_invalid += 1
                    continue
                cat_name = str(cat_obj.get("name", ""))
                norm_key = _normalize_spaces(cat_name).lower()
                if not norm_key:
                    summary.skipped_invalid += 1
                    continue

                if norm_key in seen_cats:
                    cat_id = seen_cats[norm_key]
                else:
                    cat_id_opt = _ensure_category(cur, cat_name, summary)
                    if cat_id_opt is None:
                        summary.skipped_invalid += 1
                        continue
                    cat_id = cat_id_opt
                    seen_cats[norm_key] = cat_id

                items = cat_obj.get("items", [])
                if not isinstance(items, list):
                    continue
                for item_obj in items:
                    if not isinstance(item_obj, dict):
                        summary.skipped_invalid += 1
                        continue
                    item_type = str(item_obj.get("item_type") or "note")
                    item_name = str(item_obj.get("name", ""))
                    raw_u = item_obj.get("account_username")
                    raw_p = item_obj.get("account_password")
                    raw_note = item_obj.get("note")
                    _upsert_item(
                        cur,
                        cat_id,
                        item_type,
                        item_name,
                        None if raw_u is None else str(raw_u),
                        None if raw_p is None else str(raw_p),
                        None if raw_note is None else str(raw_note),
                        summary,
                    )

    return summary


def import_csv(
    conn: psycopg.Connection, input_path: Path, mode: str = "merge"
) -> ImportSummary:
    if mode not in {"merge", "replace"}:
        raise ValueError("Chế độ import phải là 'merge' hoặc 'replace'.")
    if not input_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp CSV: {input_path}")

    summary = ImportSummary(mode=mode)
    seen_cats: dict[str, int] = {}

    with input_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "category_name" not in reader.fieldnames:
            raise ValueError("Định dạng CSV không hợp lệ: cần có cột 'category_name'.")

        rows = list(reader)

    with conn.transaction():
        with conn.cursor() as cur:
            if mode == "replace":
                cur.execute("TRUNCATE TABLE favorite_items, categories RESTART IDENTITY CASCADE;")

            for row in rows:
                cat_name = str(row.get("category_name") or "")
                norm_key = _normalize_spaces(cat_name).lower()
                if not norm_key:
                    summary.skipped_invalid += 1
                    continue

                if norm_key in seen_cats:
                    cat_id = seen_cats[norm_key]
                else:
                    cat_id_opt = _ensure_category(cur, cat_name, summary)
                    if cat_id_opt is None:
                        summary.skipped_invalid += 1
                        continue
                    cat_id = cat_id_opt
                    seen_cats[norm_key] = cat_id

                item_name = str(row.get("item_name") or "")
                if not _normalize_spaces(item_name):
                    continue
                item_type = str(row.get("item_type") or "note")
                raw_u = row.get("account_username")
                raw_p = row.get("account_password")
                raw_note = row.get("item_note")
                _upsert_item(cur, cat_id, item_type, item_name, raw_u, raw_p, raw_note, summary)

    return summary


def normalize_data(conn: psycopg.Connection, dry_run: bool = False) -> NormalizeSummary:
    summary = NormalizeSummary(dry_run=dry_run)

    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM categories ORDER BY id ASC;")
            cat_rows = cur.fetchall()
            for cat_id, name in cat_rows:
                normalized = _normalize_spaces(name)
                if not normalized or normalized == name:
                    continue
                cur.execute(
                    "SELECT id FROM categories WHERE LOWER(BTRIM(name)) = LOWER(%s) AND id <> %s;",
                    (normalized, cat_id),
                )
                if cur.fetchone() is not None:
                    summary.categories_conflicts += 1
                    continue
                summary.categories_updated += 1
                if not dry_run:
                    cur.execute(
                        "UPDATE categories SET name = %s WHERE id = %s;",
                        (normalized, cat_id),
                    )

            cur.execute(
                "SELECT id, category_id, item_type, name, account_username, note FROM favorite_items ORDER BY id ASC;"
            )
            item_rows = cur.fetchall()
            for item_id, cat_id, item_type, name, username, note in item_rows:
                norm_name = _normalize_spaces(name)
                norm_u = _normalize_spaces(username) if (item_type == "account" and username) else username
                norm_note: str | None = None
                if note is not None:
                    collapsed = _normalize_spaces(note)
                    norm_note = collapsed if collapsed else None

                name_changed = bool(norm_name) and norm_name != name
                u_changed = item_type == "account" and bool(norm_u) and norm_u != username
                note_changed = norm_note != note
                if not name_changed and not u_changed and not note_changed:
                    continue

                if name_changed:
                    cur.execute(
                        """
                        SELECT id FROM favorite_items
                        WHERE category_id = %s AND LOWER(BTRIM(name)) = LOWER(%s) AND id <> %s;
                        """,
                        (cat_id, norm_name, item_id),
                    )
                    if cur.fetchone() is not None:
                        summary.items_conflicts += 1
                        norm_name = name
                        name_changed = False

                if not name_changed and not u_changed and not note_changed:
                    continue

                if note is not None and norm_note is None:
                    summary.notes_cleared += 1
                summary.items_updated += 1
                if not dry_run:
                    cur.execute(
                        "UPDATE favorite_items SET name = %s, account_username = %s, note = %s WHERE id = %s;",
                        (norm_name, norm_u, norm_note, item_id),
                    )

    return summary


def cleanup_data(
    conn: psycopg.Connection,
    remove_empty_categories: bool = False,
    clear_blank_notes: bool = True,
    dry_run: bool = False,
) -> CleanupSummary:
    summary = CleanupSummary(dry_run=dry_run)

    with conn.transaction():
        with conn.cursor() as cur:
            if clear_blank_notes:
                if dry_run:
                    cur.execute(
                        "SELECT COUNT(*) FROM favorite_items WHERE note IS NOT NULL AND BTRIM(note) = '';"
                    )
                    summary.blank_notes_cleared = int(cur.fetchone()[0])
                else:
                    cur.execute(
                        "UPDATE favorite_items SET note = NULL WHERE note IS NOT NULL AND BTRIM(note) = '';"
                    )
                    summary.blank_notes_cleared = cur.rowcount

            if remove_empty_categories:
                if dry_run:
                    cur.execute(
                        """
                        SELECT COUNT(*)
                        FROM categories c
                        LEFT JOIN favorite_items f ON f.category_id = c.id
                        WHERE f.id IS NULL;
                        """
                    )
                    summary.empty_categories_removed = int(cur.fetchone()[0])
                else:
                    cur.execute(
                        """
                        DELETE FROM categories c
                        WHERE NOT EXISTS (
                            SELECT 1 FROM favorite_items f WHERE f.category_id = c.id
                        );
                        """
                    )
                    summary.empty_categories_removed = cur.rowcount

    return summary
