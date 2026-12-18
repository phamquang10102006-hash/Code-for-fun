from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import tempfile
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import DbConfig, load_config
from app.db import get_connection
from app.repository import (
    RepositoryError,
    create_category,
    create_item,
    delete_category,
    delete_item,
    get_category,
    list_categories,
    list_items,
    rename_category,
    update_item,
)
from app.services import (
    check_health,
    cleanup_data,
    export_csv,
    export_json,
    import_csv,
    import_json,
    normalize_data,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


class CategoryPayload(BaseModel):
    name: str


class ItemPayload(BaseModel):
    name: str
    item_type: Literal["note", "account"] = "note"
    account_username: str | None = None
    account_password: str | None = None
    note: str | None = None


class NormalizePayload(BaseModel):
    dry_run: bool = False


class CleanPayload(BaseModel):
    remove_empty_categories: bool = False
    clear_blank_notes: bool = True
    dry_run: bool = False


def create_app(cfg: DbConfig | None = None) -> FastAPI:
    app = FastAPI(title="COOP-CODE Favorites Manager", version="1.0.0")
    app.state.db_config = cfg

    def _get_cfg() -> DbConfig:
        if app.state.db_config is None:
            app.state.db_config = load_config()
        return app.state.db_config

    @app.exception_handler(RepositoryError)
    async def _repo_error_handler(_req: Request, exc: RepositoryError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def api_health() -> dict:
        config = _get_cfg()
        try:
            with get_connection(config) as conn:
                rep = check_health(conn)
            return {
                "connected": True,
                "host": config.host,
                "port": config.port,
                **asdict(rep),
            }
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Không thể kết nối PostgreSQL: {exc}",
            ) from exc

    @app.get("/api/categories")
    def api_list_categories() -> dict:
        with get_connection(_get_cfg()) as conn:
            cats = list_categories(conn)
        return {"categories": [c.to_dict() for c in cats]}

    @app.post("/api/categories", status_code=201)
    def api_create_category(payload: CategoryPayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            cat = create_category(conn, payload.name)
        return {"category": cat.to_dict(), "message": f'Đã tạo chỉ mục "{cat.name}".'}

    @app.patch("/api/categories/{category_id}")
    def api_rename_category(category_id: int, payload: CategoryPayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            cat = rename_category(conn, category_id, payload.name)
        return {"category": cat.to_dict(), "message": f'Đã đổi tên thành "{cat.name}".'}

    @app.delete("/api/categories/{category_id}")
    def api_delete_category(category_id: int) -> dict:
        with get_connection(_get_cfg()) as conn:
            removed_items = delete_category(conn, category_id)
        return {
            "deleted_id": category_id,
            "removed_items": removed_items,
            "message": f"Đã xóa chỉ mục và {removed_items} thành phần bên trong.",
        }

    @app.get("/api/categories/{category_id}/items")
    def api_list_items(category_id: int, q: str = "", item_type: str = "") -> dict:
        with get_connection(_get_cfg()) as conn:
            cat = get_category(conn, category_id)
            if cat is None:
                raise RepositoryError("not_found", "Không tìm thấy chỉ mục.", 404)
            items = list_items(conn, category_id, search=q, item_type=item_type)
        return {
            "category": cat.to_dict(),
            "items": [item.to_dict() for item in items],
        }

    @app.post("/api/categories/{category_id}/items", status_code=201)
    def api_create_item(category_id: int, payload: ItemPayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            item = create_item(
                conn,
                category_id,
                payload.name,
                payload.note,
                item_type=payload.item_type,
                raw_username=payload.account_username,
                raw_password=payload.account_password,
            )
        return {"item": item.to_dict(), "message": f'Đã thêm "{item.name}".'}

    @app.patch("/api/categories/{category_id}/items/{item_id}")
    def api_update_item(category_id: int, item_id: int, payload: ItemPayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            item = update_item(
                conn,
                item_id,
                category_id,
                payload.name,
                payload.note,
                item_type=payload.item_type,
                raw_username=payload.account_username,
                raw_password=payload.account_password,
            )
        return {"item": item.to_dict(), "message": f'Đã cập nhật "{item.name}".'}

    @app.delete("/api/categories/{category_id}/items/{item_id}")
    def api_delete_item(category_id: int, item_id: int) -> dict:
        with get_connection(_get_cfg()) as conn:
            delete_item(conn, item_id, category_id)
        return {"deleted_item_id": item_id, "message": "Đã xóa thành phần."}

    @app.get("/api/export/json")
    def api_export_json() -> Response:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "favorites_export.json"
            with get_connection(_get_cfg()) as conn:
                export_json(conn, out_path)
            content = out_path.read_bytes()
        return Response(
            content=content,
            media_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="favorites_export.json"'
            },
        )

    @app.get("/api/export/csv")
    def api_export_csv() -> Response:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "favorites_export.csv"
            with get_connection(_get_cfg()) as conn:
                export_csv(conn, out_path)
            content = out_path.read_bytes()
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="favorites_export.csv"'
            },
        )

    @app.post("/api/import")
    async def api_import(
        file: UploadFile = File(...),
        mode: Literal["merge", "replace"] = Form("merge"),
    ) -> dict:
        filename = (file.filename or "").lower()
        if filename.endswith(".json"):
            fmt = "json"
        elif filename.endswith(".csv"):
            fmt = "csv"
        else:
            raise HTTPException(
                status_code=400,
                detail="Chỉ hỗ trợ nhập tệp .json hoặc .csv.",
            )

        raw_bytes = await file.read()
        with tempfile.TemporaryDirectory() as tmpdir:
            in_path = Path(tmpdir) / f"upload.{fmt}"
            in_path.write_bytes(raw_bytes)
            try:
                with get_connection(_get_cfg()) as conn:
                    summary = (
                        import_json(conn, in_path, mode=mode)
                        if fmt == "json"
                        else import_csv(conn, in_path, mode=mode)
                    )
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Lỗi nhập dữ liệu: {exc}") from exc

        return {
            "summary": asdict(summary),
            "message": "Nhập dữ liệu hoàn tất.",
        }

    @app.post("/api/maintenance/normalize")
    def api_normalize(payload: NormalizePayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            summary = normalize_data(conn, dry_run=payload.dry_run)
        return {"summary": asdict(summary)}

    @app.post("/api/maintenance/clean")
    def api_clean(payload: CleanPayload) -> dict:
        with get_connection(_get_cfg()) as conn:
            summary = cleanup_data(
                conn,
                remove_empty_categories=payload.remove_empty_categories,
                clear_blank_notes=payload.clear_blank_notes,
                dry_run=payload.dry_run,
            )
        return {"summary": asdict(summary)}

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
