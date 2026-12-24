# Minesweeper Studio

Ứng dụng trò chơi **Minesweeper (Dò mìn)** hoàn chỉnh tích hợp **Classic Gameplay**, **Level Creator & Zero-Guess Generator**, **Constraint Solver**, **Probability Analyzer**, **Hint Manager**, **Solution Player**, **Score/Progress/Statistics**, **Session Recovery**, **Level Import/Export** và **Backup/Restore** — nằm tại `MinesweeperStudio/` và tích hợp trực tiếp vào cổng `Puzzle_Game` tại `/games/minesweeper/`.

> **Trạng thái:** Đã hoàn thành đầy đủ **Phase 1–10** (`status="available"` trên `Puzzle_Game`).

---

## 1. Cài đặt & Khởi chạy

Yêu cầu **Python 3.10+** (đã kiểm thử trên Python 3.13).

Cài phụ thuộc từ `MinesweeperStudio/requirements.txt`:
```powershell
pip install -r MinesweeperStudio/requirements.txt
```

### Chạy qua cổng tổng `Puzzle_Game` Hub
```powershell
cd Puzzle_Game
uvicorn app.main:app --reload --port 8000
```
Mở `http://127.0.0.1:8000` rồi chọn thẻ **Minesweeper Studio** (truy cập tại `http://127.0.0.1:8000/games/minesweeper/`).

### Chạy độc lập `MinesweeperStudio` (Standalone)
```powershell
cd MinesweeperStudio
uvicorn app.main:app --reload --port 8040
```
Mở `http://127.0.0.1:8040/`.

### Chạy kiểm thử tự động
```powershell
python -m pytest MinesweeperStudio/tests -v
python -m pytest Puzzle_Game/tests -v
```

---

## 2. Tính năng chính

1. **Gameplay UI & Engine (`Classic Mode`):**
   - Hỗ trợ **Beginner** (`9×9`, 10 mìn), **Intermediate** (`16×16`, 40 mìn), **Expert** (`30×16`, 99 mìn) và **Custom** (`1–60` × `1–50`, kèm `Seed`).
   - First-Click Safety rõ ràng: **Random Free Play** (`SAFE_ZERO_REGION` sinh mìn sau click đầu), **Fixed Published Level** (giữ nguyên bố cục `minePositions` đã xuất bản), và **Remix** (`allow_first_click_relocation=True`).
   - Desktop (Left click mở/chording, Right click cắm cờ/`?`, Double/Middle click Chording) & Mobile (chuyển công cụ Mở ô/Cắm cờ/`?`, nhấn giữ đánh dấu, khung cuộn ngang riêng cho bàn lớn).
   - Pause/Resume/Restart, Timer, Mine Counter (`mineCount - flagCount`, dấu `?` không trừ bộ đếm), tuyệt đối không lộ `minePositions` hay `adjacentMineCounts` ô chưa mở khi ván chưa kết thúc.
2. **Creator & Board Generator:**
   - Click & kéo tô/xóa mìn nhiều ô liên tiếp, đặt `startCell`, đánh dấu `Fixed Published`.
   - Sinh bản đồ `CLASSIC_RANDOM` hoặc `LOGIC_SOLVABLE` (Zero-Guess, dùng `MinesweeperSolver`) có giới hạn `max_attempts` và `timeout_seconds`, hỗ trợ `Seed`.
3. **Constraint Solver & Probability Analyzer:**
   - Phân tích thuần từ thông tin quan sát được (không bao giờ đọc `BoardModel.mines`).
   - `trustPlayerFlags=false` mặc định; khi bật có cảnh báo rõ và chỉ rõ giả định cờ nếu gây `CONTRADICTION`.
   - Phân rã thành phần + Convolution ngân sách mìn toàn cục + tính đối xứng non-frontier; phân loại rành mạch `EXACT`, `ESTIMATED` và `UNAVAILABLE` theo giới hạn `maxStates`, `timeoutSeconds`, `maxComponentVars`.
   - Giao diện hủy request cũ bằng `AbortController` khi chuyển tab hoặc đổi trạng thái bàn.
4. **Hint Manager & Solution Player:**
   - 5 loại gợi ý (`SAFE_CELL`, `MINE_CELL`, `LOGIC_EXPLANATION`, `PROBABILITY_HINT`, `NO_LOGIC_MOVE`), **không Auto Apply**.
   - `hintPenalty = 5` chỉ áp dụng cho Hint hợp lệ, chống tính trùng theo chữ ký trạng thái; mở tab Solver không trừ điểm.
   - `Solution Player` phát lại `Step Trace` (`Restart`, `Trước`, `Phát/Tạm dừng`, `Tiếp`, tốc độ `0.5×–4×`), không sửa trạng thái bàn chơi thật.
5. **Scoring, Progress, Level Management & Statistics:**
   - Công thức Classic Mode tính phía server: `Score = max(0, Base + CompletionBonus + EfficiencyBonus - HintPenalty)` (không có `ErrorPenalty`).
   - Theo dõi tiến trình, lịch sử ván, thống kê theo `Difficulty` và theo `Level`, quản lý cấp độ (`Built-in Presets`, `Custom Levels`, bảo vệ `Creator Maps`), và `DifficultyAnalyzer` đa yếu tố.
6. **Session Recovery, Import/Export & Data Integrity:**
   - Lưu snapshot ván `READY`/`PLAYING`/`PAUSED` trong `activeGames` (lọc bỏ `minePositions` khi trả ra API công khai), tự động khôi phục sau restart/reload, `Abandon` tách biệt khỏi Thắng/Thua.
   - Xuất/Nhập cấp độ đơn lẻ hoặc Bundle JSON (`schemaVersion=1`, `puzzleSignature`, policy trùng ID `reject`/`rename`/`overwrite`, chống path traversal, bảo vệ map Creator đã xuất bản).
   - `verify_and_repair_integrity` khử trùng lặp `history.json`, đồng bộ `player_progress.json` & `statistics.json`, và `Backup/Restore` nguyên tử kèm rollback nếu lỗi.

---

## 3. API Endpoints chính

| Nhóm | Method & Path | Mô tả |
| :--- | :--- | :--- |
| Health & Presets | `GET /`, `GET /api/health`, `GET /api/presets` | Giao diện web, health check (`phase: 10`), presets chuẩn |
| Gameplay | `POST /api/play/new`, `GET /api/play/{id}` | Tạo ván & lấy trạng thái công khai (`adjacentMineCounts` ô đóng = `null`) |
| Recovery & Abandon | `POST /api/play/{id}/resume-saved`, `POST /api/play/{id}/abandon` | Khôi phục session sau restart; hủy ván dở không tính Thắng/Thua |
| Thao tác chơi | `POST /api/play/{id}/reveal`, `/mark`, `/chord`, `/settings`, `/pause`, `/resume`, `/restart` | Mở ô, đánh dấu cờ/`?`, chording, tạm dừng, chơi lại |
| Hint & Score | `POST /api/play/{id}/hint`, `GET /api/play/{id}/score` | Yêu cầu Hint chống tính phí lặp; xem `scoreBreakdown` server |
| Creator | `POST /api/creator/validate`, `POST /api/creator/generate`, `GET/POST /api/creator/maps`, `GET/DELETE /api/creator/maps/{id}` | Kiểm tra, sinh bản đồ Zero-Guess/Random, lưu & quản lý bản đồ Creator |
| Solver & Prob | `POST /api/solver/analyze` | Phân tích suy luận + xác suất (`EXACT`/`ESTIMATED`/`UNAVAILABLE`) + Step Trace |
| Progress & Stats | `GET /api/progress`, `GET /api/history`, `GET /api/statistics` | Tiến trình (đã lọc dữ liệu nhạy cảm), lịch sử ván, thống kê |
| Levels & Diff | `GET/POST /api/levels`, `GET/PUT/DELETE /api/levels/{id}`, `POST /api/levels/{id}/play`, `POST /api/difficulty/analyze` | Quản lý Built-in / Custom / Creator levels & phân tích độ khó đa yếu tố |
| Import / Export | `GET /api/levels/{id}/export`, `POST /api/levels/export`, `POST /api/levels/import` | Xuất/nhập level đơn lẻ hoặc bundle (`schemaVersion=1`) |
| Data Integrity | `GET /api/integrity/check`, `POST /api/integrity/repair`, `GET /api/integrity/backup`, `POST /api/integrity/restore` | Kiểm tra/đồng bộ dữ liệu, xuất Backup JSON & khôi phục có rollback |

*(Khi chạy qua Hub, mọi endpoint đều có tiền tố `/games/minesweeper`, ví dụ `/games/minesweeper/api/health`.)*

---

## 4. Tài liệu chi tiết (`docs/`)
- [Architecture.md](docs/Architecture.md)
- [GameRules.md](docs/GameRules.md)
- [DataModel.md](docs/DataModel.md)
- [DevelopmentPlan.md](docs/DevelopmentPlan.md)
