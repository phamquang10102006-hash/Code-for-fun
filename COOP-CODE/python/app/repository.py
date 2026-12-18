from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg import errors as pg_errors


def _fmt_utc(dt: datetime | None) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _clean_text(text: str | None) -> str:
    return (text or "").strip()


class RepositoryError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass
class CategoryRecord:
    id: int
    name: str
    created_at_utc: str
    updated_at_utc: str
    item_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "created_at_utc": self.created_at_utc,
            "updated_at_utc": self.updated_at_utc,
            "item_count": self.item_count,
        }


@dataclass
class FavoriteItemRecord:
    id: int
    category_id: int
    item_type: str
    name: str
    account_username: str | None
    account_password: str | None
    note: str | None
    created_at_utc: str
    updated_at_utc: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category_id": self.category_id,
            "item_type": self.item_type,
            "name": self.name,
            "account_username": self.account_username,
            "account_password": self.account_password,
            "note": self.note,
            "created_at_utc": self.created_at_utc,
            "updated_at_utc": self.updated_at_utc,
        }


def list_categories(conn: psycopg.Connection) -> list[CategoryRecord]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.name, c.created_at, c.updated_at, COUNT(f.id)::INT
            FROM categories c
            LEFT JOIN favorite_items f ON f.category_id = c.id
            GROUP BY c.id, c.name, c.created_at, c.updated_at
            ORDER BY c.id ASC;
            """
        )
        rows = cur.fetchall()
    return [
        CategoryRecord(
            id=row[0],
            name=row[1],
            created_at_utc=_fmt_utc(row[2]),
            updated_at_utc=_fmt_utc(row[3]),
            item_count=row[4],
        )
        for row in rows
    ]


def get_category(conn: psycopg.Connection, category_id: int) -> CategoryRecord | None:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.name, c.created_at, c.updated_at, COUNT(f.id)::INT
            FROM categories c
            LEFT JOIN favorite_items f ON f.category_id = c.id
            WHERE c.id = %s
            GROUP BY c.id, c.name, c.created_at, c.updated_at;
            """,
            (category_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return CategoryRecord(
        id=row[0],
        name=row[1],
        created_at_utc=_fmt_utc(row[2]),
        updated_at_utc=_fmt_utc(row[3]),
        item_count=row[4],
    )


def create_category(conn: psycopg.Connection, raw_name: str) -> CategoryRecord:
    name = _clean_text(raw_name)
    if not name:
        raise RepositoryError("empty_name", "Tên chỉ mục không được để trống.", 400)

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM categories WHERE LOWER(BTRIM(name)) = LOWER(BTRIM(%s));",
                    (name,),
                )
                if cur.fetchone() is not None:
                    raise RepositoryError(
                        "duplicate_name",
                        "Tên chỉ mục đã tồn tại (không phân biệt hoa thường).",
                        409,
                    )
                cur.execute(
                    """
                    INSERT INTO categories (name)
                    VALUES (%s)
                    RETURNING id, name, created_at, updated_at;
                    """,
                    (name,),
                )
                row = cur.fetchone()
    except pg_errors.UniqueViolation as exc:
        raise RepositoryError(
            "duplicate_name",
            "Tên chỉ mục đã tồn tại (không phân biệt hoa thường).",
            409,
        ) from exc

    return CategoryRecord(
        id=row[0],
        name=row[1],
        created_at_utc=_fmt_utc(row[2]),
        updated_at_utc=_fmt_utc(row[3]),
        item_count=0,
    )


def rename_category(
    conn: psycopg.Connection, category_id: int, new_raw_name: str
) -> CategoryRecord:
    name = _clean_text(new_raw_name)
    if not name:
        raise RepositoryError("empty_name", "Tên chỉ mục mới không được để trống.", 400)

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM categories WHERE id = %s;", (category_id,))
                if cur.fetchone() is None:
                    raise RepositoryError("not_found", "Không tìm thấy chỉ mục cần sửa.", 404)
                cur.execute(
                    """
                    SELECT id FROM categories
                    WHERE LOWER(BTRIM(name)) = LOWER(BTRIM(%s)) AND id <> %s;
                    """,
                    (name, category_id),
                )
                if cur.fetchone() is not None:
                    raise RepositoryError(
                        "duplicate_name",
                        "Tên chỉ mục mới bị trùng với chỉ mục khác.",
                        409,
                    )
                cur.execute(
                    "UPDATE categories SET name = %s WHERE id = %s;",
                    (name, category_id),
                )
    except pg_errors.UniqueViolation as exc:
        raise RepositoryError(
            "duplicate_name",
            "Tên chỉ mục mới bị trùng với chỉ mục khác.",
            409,
        ) from exc

    updated = get_category(conn, category_id)
    assert updated is not None
    return updated


def delete_category(conn: psycopg.Connection, category_id: int) -> int:
    existing = get_category(conn, category_id)
    if existing is None:
        raise RepositoryError("not_found", "Không tìm thấy chỉ mục cần xóa.", 404)

    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("DELETE FROM categories WHERE id = %s;", (category_id,))
    return existing.item_count


def _validate_item_fields(
    item_type: str,
    raw_name: str,
    raw_username: str | None,
    raw_password: str | None,
    raw_note: str | None,
) -> tuple[str, str, str | None, str | None, str | None]:
    if item_type not in {"note", "account"}:
        raise RepositoryError(
            "invalid_type",
            "Loại thành phần chỉ chấp nhận 'note' (ghi chú) hoặc 'account' (tài khoản).",
            400,
        )
    name = _clean_text(raw_name)
    if not name:
        raise RepositoryError("empty_name", "Tên thành phần không được để trống.", 400)

    username: str | None = None
    password: str | None = None
    if item_type == "account":
        username = _clean_text(raw_username)
        if not username:
            raise RepositoryError(
                "empty_username",
                "Tên đăng nhập không được để trống đối với loại tài khoản.",
                400,
            )
        password = raw_password or ""
        if not password:
            raise RepositoryError(
                "empty_password",
                "Mật khẩu không được để trống đối với loại tài khoản.",
                400,
            )

    cleaned_note = _clean_text(raw_note)
    note: str | None = cleaned_note if cleaned_note else None
    return item_type, name, username, password, note


def list_items(
    conn: psycopg.Connection,
    category_id: int,
    search: str = "",
    item_type: str = "",
) -> list[FavoriteItemRecord]:
    if get_category(conn, category_id) is None:
        raise RepositoryError("not_found", "Không tìm thấy chỉ mục.", 404)

    q = _clean_text(search)
    t = _clean_text(item_type)
    if t and t not in {"note", "account"}:
        raise RepositoryError("invalid_type", "Bộ lọc loại không hợp lệ.", 400)

    clauses = ["category_id = %s"]
    params: list[Any] = [category_id]
    if t:
        clauses.append("item_type = %s")
        params.append(t)
    if q:
        like = f"%{q}%"
        clauses.append(
            "(name ILIKE %s OR COALESCE(note, '') ILIKE %s OR COALESCE(account_username, '') ILIKE %s)"
        )
        params.extend([like, like, like])

    sql = (
        "SELECT id, category_id, item_type, name, account_username, account_password, note, created_at, updated_at "
        f"FROM favorite_items WHERE {' AND '.join(clauses)} ORDER BY id ASC;"
    )
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [
        FavoriteItemRecord(
            id=row[0],
            category_id=row[1],
            item_type=row[2],
            name=row[3],
            account_username=row[4],
            account_password=row[5],
            note=row[6],
            created_at_utc=_fmt_utc(row[7]),
            updated_at_utc=_fmt_utc(row[8]),
        )
        for row in rows
    ]


def create_item(
    conn: psycopg.Connection,
    category_id: int,
    raw_name: str,
    raw_note: str | None = None,
    item_type: str = "note",
    raw_username: str | None = None,
    raw_password: str | None = None,
) -> FavoriteItemRecord:
    validated_type, name, username, password, note = _validate_item_fields(
        item_type, raw_name, raw_username, raw_password, raw_note
    )

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM categories WHERE id = %s;", (category_id,))
                if cur.fetchone() is None:
                    raise RepositoryError("not_found", "Chỉ mục không tồn tại.", 404)
                cur.execute(
                    """
                    SELECT id FROM favorite_items
                    WHERE category_id = %s AND LOWER(BTRIM(name)) = LOWER(BTRIM(%s));
                    """,
                    (category_id, name),
                )
                if cur.fetchone() is not None:
                    raise RepositoryError(
                        "duplicate_name",
                        "Thành phần này đã tồn tại trong chỉ mục.",
                        409,
                    )
                cur.execute(
                    """
                    INSERT INTO favorite_items (
                        category_id, item_type, name, account_username, account_password, note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, category_id, item_type, name, account_username, account_password, note, created_at, updated_at;
                    """,
                    (category_id, validated_type, name, username, password, note),
                )
                row = cur.fetchone()
    except pg_errors.UniqueViolation as exc:
        raise RepositoryError(
            "duplicate_name",
            "Thành phần này đã tồn tại trong chỉ mục.",
            409,
        ) from exc

    return FavoriteItemRecord(
        id=row[0],
        category_id=row[1],
        item_type=row[2],
        name=row[3],
        account_username=row[4],
        account_password=row[5],
        note=row[6],
        created_at_utc=_fmt_utc(row[7]),
        updated_at_utc=_fmt_utc(row[8]),
    )


def update_item(
    conn: psycopg.Connection,
    item_id: int,
    category_id: int,
    raw_name: str,
    raw_note: str | None = None,
    item_type: str = "note",
    raw_username: str | None = None,
    raw_password: str | None = None,
) -> FavoriteItemRecord:
    validated_type, name, username, password, note = _validate_item_fields(
        item_type, raw_name, raw_username, raw_password, raw_note
    )

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM favorite_items WHERE id = %s AND category_id = %s;",
                    (item_id, category_id),
                )
                if cur.fetchone() is None:
                    raise RepositoryError(
                        "not_found",
                        "Không tìm thấy thành phần trong chỉ mục này.",
                        404,
                    )
                cur.execute(
                    """
                    SELECT id FROM favorite_items
                    WHERE category_id = %s
                      AND LOWER(BTRIM(name)) = LOWER(BTRIM(%s))
                      AND id <> %s;
                    """,
                    (category_id, name, item_id),
                )
                if cur.fetchone() is not None:
                    raise RepositoryError(
                        "duplicate_name",
                        "Tên thành phần bị trùng với mục khác trong cùng chỉ mục.",
                        409,
                    )
                cur.execute(
                    """
                    UPDATE favorite_items
                    SET item_type = %s,
                        name = %s,
                        account_username = %s,
                        account_password = %s,
                        note = %s
                    WHERE id = %s AND category_id = %s
                    RETURNING id, category_id, item_type, name, account_username, account_password, note, created_at, updated_at;
                    """,
                    (validated_type, name, username, password, note, item_id, category_id),
                )
                row = cur.fetchone()
    except pg_errors.UniqueViolation as exc:
        raise RepositoryError(
            "duplicate_name",
            "Tên thành phần bị trùng với mục khác trong cùng chỉ mục.",
            409,
        ) from exc

    return FavoriteItemRecord(
        id=row[0],
        category_id=row[1],
        item_type=row[2],
        name=row[3],
        account_username=row[4],
        account_password=row[5],
        note=row[6],
        created_at_utc=_fmt_utc(row[7]),
        updated_at_utc=_fmt_utc(row[8]),
    )


def delete_item(conn: psycopg.Connection, item_id: int, category_id: int) -> None:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM favorite_items WHERE id = %s AND category_id = %s RETURNING id;",
                (item_id, category_id),
            )
            if cur.fetchone() is None:
                raise RepositoryError(
                    "not_found",
                    "Không tìm thấy thành phần trong chỉ mục này.",
                    404,
                )
