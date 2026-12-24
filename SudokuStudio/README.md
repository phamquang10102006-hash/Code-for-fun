# Sudoku Studio

Ứng dụng thiết kế đề (**Creator & DifficultyAnalyzer**), giải tự động đa kích thước (**Logic CSP + MRV Backtracking**), phát lại từng bước suy luận (**Solution Player**), gợi ý logic (**Hint System**) và chơi trực tiếp (**Gameplay**) cho **Sudoku `4×4`, `9×9`, `16×16`** — đặt trong `SudokuStudio/` và tích hợp trực tiếp vào cổng `Puzzle_Game` tại `/games/sudoku/`.

## 1. Cài đặt & Khởi chạy

Yêu cầu Python 3.10+ (đã kiểm thử trên Python 3.13):

### Chạy qua cổng tổng `Puzzle_Game` (Khuyến nghị)
```powershell
cd Puzzle_Game
uvicorn app.main:app --reload --port 8000
```
Mở `http://127.0.0.1:8000` rồi chọn **Sudoku Studio** (`/games/sudoku/`).

### Hoặc chạy độc lập `SudokuStudio`
```powershell
cd SudokuStudio
uvicorn app.main:app --reload --port 8030
```

### Chạy kiểm thử
```powershell
python -m pytest SudokuStudio/tests -v
```

## 2. Quy chuẩn cấu hình & dữ liệu
- **4×4** (`boxRows=2, boxColumns=2`): `1–4`
- **9×9** (`boxRows=3, boxColumns=3`): `1–9`
- **16×16** (`boxRows=4, boxColumns=4`): thống nhất `1–9` và `A–G`
- **Ô trống chuẩn**: luôn lưu là `null` (`None` trong Python); parser đầu vào hỗ trợ chuẩn hóa `0`, `.`, `""`, `null` → `null` và `a–g` → `A–G`.

## 3. Cấu trúc module trong `app/engine/`
- `board_config.py` (`BoardConfig`): Cấu hình động `size`, `boxRows`, `boxColumns`, `symbols` (không hardcode `9×9`).
- `sudoku_cell.py` (`SudokuCell`) & `sudoku_board.py` (`SudokuBoard`): Trạng thái ô, khóa ô đề bài, tọa độ hàng/cột/khối/peers.
- `sudoku_validator.py` (`SudokuValidator`, `ValidationCode`): 7 mã kiểm tra (`DUPLICATE_ROW`, `DUPLICATE_COLUMN`, `DUPLICATE_BOX`, `INVALID_SYMBOL`, `INVALID_GIVEN`, `INCOMPLETE_BOARD`, `VALID_COMPLETED_BOARD`) + parser Text/JSON.
- `candidate_manager.py` (`CandidateManager`): Quản lý tập ứng viên & snapshot quay lui.
- `sudoku_engine.py` (`SudokuEngine`): Điều phối lõi tách biệt hoàn toàn với UI.
- `sudoku_solver.py` (`SudokuSolver`): 7 kỹ thuật suy luận logic + MRV Backtracking + Forward Checking + Memoization + 5 trạng thái kết quả.
- `difficulty_analyzer.py` (`DifficultyAnalyzer`): Phân loại độ khó bằng cả ngưỡng ô trống riêng theo kích thước lẫn kỹ thuật Solver cần dùng.
- `sudoku_generator.py` (`SudokuGenerator`): Sinh bảng hợp lệ và tạo đề kiểm chứng duy nhất nghiệm.
- `hint_manager.py` (`HintManager`): Gợi ý logic có giải thích (tách bạch suy luận logic vs giả thiết Backtracking).
- `solution_player.py` (`SolutionPlayer`): Phát lại từng bước thực tế kèm `candidateChanges`.
- `score_manager.py` (`ScoreManager`): `Score = max(0, Base(100) + NoHint(20) + NoError(20) - 5×Hint - 2×Error)`.
- `level_manager.py` (`LevelManager`): Quản lý `data/levels/`, tiến độ tách biệt `data/progress/` (kèm `puzzleSignature`) và lịch sử `history.json`.
- `game_manager.py` (`GameManager`): Gameplay với kiểm lỗi luôn bật (phân biệt nghiệm duy nhất vs nhiều nghiệm CSP).

## 4. Bộ tài liệu (`docs/`)
- [Architecture.md](docs/Architecture.md)
- [GameRules.md](docs/GameRules.md)
- [DataModel.md](docs/DataModel.md)
- [DevelopmentPlan.md](docs/DevelopmentPlan.md)
- [SolverAlgorithm.md](docs/SolverAlgorithm.md)
- [UserGuide.md](docs/UserGuide.md)
- [TestingReport.md](docs/TestingReport.md)
