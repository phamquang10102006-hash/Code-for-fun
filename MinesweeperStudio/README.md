# Minesweeper Studio

Ứng dụng trò chơi **Minesweeper (Dò mìn)** tích hợp Gameplay, Creator, Constraint Solver, Probability Analyzer, Hint, Solution Player, Level Manager và Score Manager — nằm tại `MinesweeperStudio/` và tích hợp trực tiếp vào cổng `Puzzle_Game` tại `/games/minesweeper/`.

> **Trạng thái hiện tại**: Đã hoàn thành **Phase 1 — Architecture and Integration Foundation** (khung thư mục, tài liệu kiến trúc, FastAPI app tối thiểu, giao diện nền tảng với `APP_BASE`, và tích hợp route `/games/minesweeper/` vào `Puzzle_Game`). Các tính năng Gameplay, Creator, Solver, Probability Analyzer sẽ được triển khai ở Phase 2–10.

## 1. Cài đặt & Khởi chạy

Yêu cầu Python 3.10+ (đã kiểm thử trên Python 3.13):

### Chạy qua cổng tổng `Puzzle_Game`
```powershell
cd Puzzle_Game
uvicorn app.main:app --reload --port 8000
```
Mở `http://127.0.0.1:8000` rồi chọn **Minesweeper Studio** (`/games/minesweeper/`).

### Hoặc chạy độc lập `MinesweeperStudio`
```powershell
cd MinesweeperStudio
uvicorn app.main:app --reload --port 8040
```
Mở `http://127.0.0.1:8040`.

### Chạy kiểm thử
```powershell
python -m pytest MinesweeperStudio/tests -v
python -m pytest Puzzle_Game/tests -v
```

## 2. Tài liệu kiến trúc (`docs/`)
- [Architecture.md](docs/Architecture.md)
- [GameRules.md](docs/GameRules.md)
- [DataModel.md](docs/DataModel.md)
- [DevelopmentPlan.md](docs/DevelopmentPlan.md)
