from __future__ import annotations

import argparse
from pathlib import Path
import sys

from app.config import DbConfig, load_config
from app.db import get_connection
from app.services import (
    CleanupSummary,
    ImportSummary,
    NormalizeSummary,
    check_health,
    cleanup_data,
    export_csv,
    export_json,
    import_csv,
    import_json,
    normalize_data,
)


def _configure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")


def _read_input(prompt: str) -> str | None:
    try:
        return input(prompt).lstrip("\ufeff").strip()
    except EOFError:
        return None


def _confirm(prompt: str) -> bool:
    ans = _read_input(prompt)
    return ans is not None and ans.lower() in {"y", "yes", "c", "co"}


def _print_health(cfg: DbConfig) -> None:
    with get_connection(cfg) as conn:
        rep = check_health(conn)
    print("\n--- TRẠNG THÁI KẾT NỐI POSTGRESQL ---")
    print(f"Host/Port   : {cfg.host}:{cfg.port}")
    print(f"Database    : {rep.database} (user: {rep.user})")
    print(f"Timezone    : {rep.timezone}")
    print(f"Phiên bản   : {rep.postgres_version}")
    print(f"Các bảng    : {', '.join(rep.tables) if rep.tables else '(chưa có bảng)'}")
    print(f"Số chỉ mục  : {rep.category_count} (trống: {rep.empty_category_count})")
    print(f"Số thành phần: {rep.item_count}")


def _print_import_summary(summary: ImportSummary, source: Path) -> None:
    print(f"\nHoàn tất nhập từ: {source} (chế độ: {summary.mode})")
    print(f"  - Chỉ mục thêm mới   : {summary.categories_added}")
    print(f"  - Chỉ mục đã có      : {summary.categories_existing}")
    print(f"  - Thành phần thêm mới: {summary.items_added}")
    print(f"  - Thành phần cập nhật: {summary.items_updated}")
    print(f"  - Thành phần giữ nguyên: {summary.items_unchanged}")
    print(f"  - Bản ghi bỏ qua lỗi : {summary.skipped_invalid}")


def _print_normalize_summary(summary: NormalizeSummary) -> None:
    prefix = "[XEM TRƯỚC DRY-RUN] " if summary.dry_run else ""
    print(f"\n{prefix}Kết quả chuẩn hóa dữ liệu:")
    print(f"  - Chỉ mục cần/đã chuẩn hóa   : {summary.categories_updated}")
    print(f"  - Chỉ mục bị trùng (bỏ qua)  : {summary.categories_conflicts}")
    print(f"  - Thành phần cần/đã chuẩn hóa: {summary.items_updated}")
    print(f"  - Thành phần bị trùng (bỏ qua): {summary.items_conflicts}")
    print(f"  - Ghi chú rỗng đưa về NULL   : {summary.notes_cleared}")


def _print_cleanup_summary(summary: CleanupSummary) -> None:
    prefix = "[XEM TRƯỚC DRY-RUN] " if summary.dry_run else ""
    print(f"\n{prefix}Kết quả dọn dẹp dữ liệu:")
    print(f"  - Ghi chú trắng đưa về NULL: {summary.blank_notes_cleared}")
    print(f"  - Chỉ mục rỗng đã/sẽ xóa   : {summary.empty_categories_removed}")


def _resolve_path(raw: str, default_path: Path) -> Path:
    if not raw:
        return default_path
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
    return p


def run_interactive(cfg: DbConfig) -> int:
    while True:
        print("\n==================================================")
        print("   CÔNG CỤ PHỤ TRỢ PYTHON - SỞ THÍCH (POSTGRES)")
        print("==================================================")
        print("1. Kiểm tra kết nối & thống kê Database")
        print("2. Xuất dữ liệu ra JSON")
        print("3. Xuất dữ liệu ra CSV")
        print("4. Nhập dữ liệu từ JSON")
        print("5. Nhập dữ liệu từ CSV")
        print("6. Chuẩn hóa dữ liệu (khoảng trắng, ghi chú rỗng -> NULL)")
        print("7. Dọn dẹp dữ liệu (ghi chú trắng / chỉ mục rỗng)")
        print("8. Khởi chạy Web UI (http://127.0.0.1:8000)")
        print("0. Thoát")

        choice = _read_input("Chọn chức năng (0..8): ")
        if choice is None or choice == "0":
            print("Tạm biệt!")
            return 0

        try:
            if choice == "1":
                _print_health(cfg)
            elif choice == "2":
                default_json = cfg.export_dir / "favorites_export.json"
                raw = _read_input(f"Đường dẫn file JSON [Enter = {default_json}]: ")
                if raw is None:
                    return 0
                out_path = _resolve_path(raw, default_json)
                with get_connection(cfg) as conn:
                    saved, cat_cnt, item_cnt = export_json(conn, out_path)
                print(f"Đã xuất {cat_cnt} chỉ mục và {item_cnt} thành phần ra: {saved}")
            elif choice == "3":
                default_csv = cfg.export_dir / "favorites_export.csv"
                raw = _read_input(f"Đường dẫn file CSV [Enter = {default_csv}]: ")
                if raw is None:
                    return 0
                out_path = _resolve_path(raw, default_csv)
                with get_connection(cfg) as conn:
                    saved, row_cnt = export_csv(conn, out_path)
                print(f"Đã xuất {row_cnt} dòng dữ liệu ra: {saved}")
            elif choice in {"4", "5"}:
                ext = "json" if choice == "4" else "csv"
                default_in = cfg.export_dir / f"favorites_export.{ext}"
                raw = _read_input(f"Đường dẫn file {ext.upper()} cần nhập [Enter = {default_in}]: ")
                if raw is None:
                    return 0
                in_path = _resolve_path(raw, default_in)
                mode_raw = _read_input("Chọn chế độ (1 = gộp merge [mặc định], 2 = ghi đè replace): ")
                if mode_raw is None:
                    return 0
                mode = "replace" if mode_raw == "2" else "merge"
                if mode == "replace" and not _confirm(
                    "Cảnh báo: Chế độ 'replace' sẽ XÓA TOÀN BỘ dữ liệu hiện có trước khi nhập. Xác nhận? (y/n): "
                ):
                    print("Đã hủy thao tác nhập.")
                    continue
                with get_connection(cfg) as conn:
                    summary = (
                        import_json(conn, in_path, mode=mode)
                        if choice == "4"
                        else import_csv(conn, in_path, mode=mode)
                    )
                _print_import_summary(summary, in_path)
            elif choice == "6":
                dry = _confirm("Chỉ xem trước (dry-run) không ghi DB? (y/n): ")
                with get_connection(cfg) as conn:
                    summary = normalize_data(conn, dry_run=dry)
                _print_normalize_summary(summary)
            elif choice == "7":
                remove_empty = _confirm("Có xóa luôn các chỉ mục rỗng (0 thành phần) không? (y/n): ")
                dry = _confirm("Chỉ xem trước (dry-run) không ghi DB? (y/n): ")
                if remove_empty and not dry and not _confirm(
                    "Xác nhận xóa vĩnh viễn các chỉ mục không có thành phần nào? (y/n): "
                ):
                    print("Đã hủy xóa chỉ mục rỗng.")
                    remove_empty = False
                with get_connection(cfg) as conn:
                    summary = cleanup_data(
                        conn,
                        remove_empty_categories=remove_empty,
                        clear_blank_notes=True,
                        dry_run=dry,
                    )
                _print_cleanup_summary(summary)
            elif choice == "8":
                _run_web_server(cfg, host="127.0.0.1", port=8000)
            else:
                print("Lựa chọn không hợp lệ. Vui lòng chọn 0..8.")
        except Exception as exc:
            print(f"Lỗi thao tác: {exc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Công cụ phụ trợ Python kết nối PostgreSQL (COOP-CODE)."
    )
    parser.add_argument("--env", help="Đường dẫn tới file .env (mặc định tự tìm COOP-CODE/.env).")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("check", help="Kiểm tra kết nối & thống kê database.")

    p_exp = sub.add_parser("export", help="Xuất dữ liệu ra JSON hoặc CSV.")
    p_exp.add_argument("--format", choices=["json", "csv"], required=True)
    p_exp.add_argument("--out", help="Đường dẫn file đầu ra.")

    p_imp = sub.add_parser("import", help="Nhập dữ liệu từ JSON hoặc CSV.")
    p_imp.add_argument("--format", choices=["json", "csv"], required=True)
    p_imp.add_argument("--file", required=True, help="Đường dẫn file đầu vào.")
    p_imp.add_argument("--mode", choices=["merge", "replace"], default="merge")

    p_norm = sub.add_parser("normalize", help="Chuẩn hóa khoảng trắng và ghi chú rỗng.")
    p_norm.add_argument("--dry-run", action="store_true")

    p_clean = sub.add_parser("clean", help="Dọn dẹp ghi chú trắng và tùy chọn xóa chỉ mục rỗng.")
    p_clean.add_argument("--remove-empty-categories", action="store_true")
    p_clean.add_argument("--dry-run", action="store_true")

    p_web = sub.add_parser("web", help="Khởi chạy giao diện Web UI (FastAPI).")
    p_web.add_argument("--host", default="127.0.0.1")
    p_web.add_argument("--port", type=int, default=8000)

    return parser


def _run_web_server(cfg: DbConfig, host: str, port: int) -> None:
    import uvicorn
    from app.web import create_app

    print(f"\nĐang mở Web UI tại: http://{host}:{port}  (nhấn Ctrl+C để dừng)")
    uvicorn.run(create_app(cfg), host=host, port=port)


def main(argv: list[str] | None = None) -> int:
    _configure_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.env)
    except Exception as exc:
        print(f"Lỗi cấu hình .env: {exc}", file=sys.stderr)
        return 1

    if args.command is None:
        return run_interactive(cfg)

    try:
        if args.command == "check":
            _print_health(cfg)
            return 0

        if args.command == "export":
            default_out = cfg.export_dir / f"favorites_export.{args.format}"
            out_path = _resolve_path(args.out or "", default_out)
            with get_connection(cfg) as conn:
                if args.format == "json":
                    saved, cat_cnt, item_cnt = export_json(conn, out_path)
                    print(f"Đã xuất {cat_cnt} chỉ mục và {item_cnt} thành phần ra: {saved}")
                else:
                    saved, row_cnt = export_csv(conn, out_path)
                    print(f"Đã xuất {row_cnt} dòng dữ liệu ra: {saved}")
            return 0

        if args.command == "import":
            in_path = Path(args.file).expanduser().resolve()
            with get_connection(cfg) as conn:
                summary = (
                    import_json(conn, in_path, mode=args.mode)
                    if args.format == "json"
                    else import_csv(conn, in_path, mode=args.mode)
                )
            _print_import_summary(summary, in_path)
            return 0

        if args.command == "normalize":
            with get_connection(cfg) as conn:
                summary = normalize_data(conn, dry_run=args.dry_run)
            _print_normalize_summary(summary)
            return 0

        if args.command == "clean":
            with get_connection(cfg) as conn:
                summary = cleanup_data(
                    conn,
                    remove_empty_categories=args.remove_empty_categories,
                    clear_blank_notes=True,
                    dry_run=args.dry_run,
                )
            _print_cleanup_summary(summary)
            return 0

        if args.command == "web":
            _run_web_server(cfg, host=args.host, port=args.port)
            return 0
    except Exception as exc:
        print(f"Lỗi thực thi: {exc}", file=sys.stderr)
        return 1

    return 0
