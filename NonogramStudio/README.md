# Nonogram Studio

Ứng dụng thiết kế màn chơi (**Creator**), giải tự động quy mô lớn (**DP Line Solver + CSP + Backtracking**), phát lại từng bước suy luận (**Solution Player**), gợi ý logic (**Hint System**) và chơi trực tiếp (**Gameplay**) cho trò chơi **Nonogram (Picross)** — nằm trong thư mục độc lập `NonogramStudio/` và được tích hợp trực tiếp vào cổng `Puzzle_Game` tại `/games/nonogram/`.

## 1. Cài đặt & Khởi chạy

Yêu cầu Python 3.10+ (đã kiểm thử trên Python 3.13):

### Chạy qua cổng tổng `Puzzle_Game` (Khuyến nghị)
```powershell
cd Puzzle_Game
uvicorn app.main:app --reload --port 8000
```
Mở `http://127.0.0.1:8000` rồi nhấn vào hình đại diện hoặc tên **Nonogram** (`/games/nonogram/`).

### Hoặc chạy độc lập `NonogramStudio`
```powershell
cd NonogramStudio
uvicorn app.main:app --reload --port 8020
```

### Chạy kiểm thử
```powershell
python -m pytest NonogramStudio/tests -v
```

## 2. Cấu trúc 12 module trong `app/engine/`
- `cell_manager.py` (`CellManager`, `CellState`): 3 trạng thái `UNKNOWN`, `FILLED`, `EMPTY` và hàm kéo tô đa ô 1 lần/stroke.
- `board_manager.py` (`BoardManager`): Bảng `height × width` (`5×5`..`25×25`+, chữ nhật) kèm `undo`/`redo` cho Editor.
- `clue_generator.py` (`ClueGenerator`): Sinh gợi ý hàng/cột với quy ước dòng toàn trắng là `[]`.
- `clue_validator.py` (`ClueValidator`): Kiểm tra từng dòng, tổng hàng/cột và chuẩn hóa `[0]` → `[]` ở chế độ tương thích.
- `puzzle_validator.py` (`PuzzleValidator`): Phân tích Text (`Rows:`/`Columns:`) và JSON chuẩn (`width`, `height`, `rows`, `columns`).
- `puzzle_solver.py` (`PuzzleSolver`): Hybrid DP Line Solver $O(L \cdot K)$ + Pattern enumeration + Constraint Propagation + MCF Backtracking + Memoization với 4 giới hạn và 5 trạng thái.
- `puzzle_analyzer.py` (`PuzzleAnalyzer`): Phân loại nghiệm duy nhất / nhiều nghiệm / vô nghiệm và tìm các ô chắc chắn.
- `hint_manager.py` (`HintManager`): Gợi ý ô đen, ô trắng hoặc hàng/cột có chứng minh suy luận logic.
- `score_manager.py` (`ScoreManager`): Công thức `max(0, Base + Bonus - Penalty)` cấu hình theo từng màn.
- `game_manager.py` (`GameManager`): Chơi trực tiếp hỗ trợ `Puzzle Validation` (CSP mặc định) và `Answer Validation`.
- `level_manager.py` (`LevelManager`): Lưu trữ JSON, tìm kiếm, lọc độ khó/pack/yêu thích, sao chép và xuất/nhập đơn hoặc hàng loạt.
- `solution_player.py` (`SolutionPlayer`): Phát lại lịch sử suy luận thực tế (`Next`, `Prev`, `Play`, `Pause`, `Reset`, chọn tốc độ).

## 3. Bộ tài liệu chi tiết (`docs/`)
- [Architecture.md](docs/Architecture.md)
- [GameRules.md](docs/GameRules.md)
- [DataModel.md](docs/DataModel.md)
- [DevelopmentPlan.md](docs/DevelopmentPlan.md)
- [SolverAlgorithm.md](docs/SolverAlgorithm.md)
- [UserGuide.md](docs/UserGuide.md)
- [TestingReport.md](docs/TestingReport.md)
