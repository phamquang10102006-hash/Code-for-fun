# Puzzle_Game — Giao Diện Tổng (Game Hub Portal)

Trang cổng chung (**Game**) hiển thị hình đại diện và tên của các trò chơi trí tuệ (`Number_Match`, `Nonogram`, `Sudoku`, ...). Khi nhấn vào hình đại diện hoặc tên trò chơi, hệ thống sẽ mở đúng giao diện của trò chơi đó.

## Cấu trúc thư mục

- `app/registry.py`: Danh sách đăng ký các trò chơi (`Number_Match`, `Nonogram`, `Sudoku`, ...), trạng thái (`Đã có` / `Đang triển khai`), hình đại diện và đường dẫn mở.
- `app/main.py`: FastAPI portal server phục vụ trang **Game** tại `/` (và `/game`), mount trực tiếp ứng dụng `NumberMatchStudio` tại `/games/number-match/`, và phục vụ trang trạng thái riêng cho các game đang triển khai tại `/games/{slug}/`.
- `app/static/`: Giao diện trang chủ `Game`, trang chi tiết `game-coming.html`, CSS responsive và bộ hình đại diện SVG (`images/number-match.svg`, `images/nonogram.svg`, `images/sudoku.svg`).
- `tests/test_hub.py`: Kiểm thử portal, API danh sách game, mount `/games/number-match/` và các route game.

## Cách chạy

Từ thư mục gốc repo:

```powershell
cd Puzzle_Game
uvicorn app.main:app --reload --port 8000
```

Mở trình duyệt tại: `http://127.0.0.1:8000` (hoặc `http://127.0.0.1:8000/game`).

## Chạy kiểm thử

```powershell
python -m pytest Puzzle_Game/tests -v
python -m pytest NumberMatchStudio/tests -v
```
