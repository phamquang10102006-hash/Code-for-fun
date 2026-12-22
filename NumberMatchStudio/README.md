# Number Match Studio

Ứng dụng thiết kế màn chơi (**Level Creator**), kiểm thử luật chơi (**Game Engine**) và giải tự động (**Puzzle Solver** + **Solution Player**) cho trò chơi **Number Match**.

## 1. Cài đặt & Chạy ứng dụng

Yêu cầu Python 3.10+ (đã kiểm thử trên Python 3.13):

```powershell
cd NumberMatchStudio
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8010
```

Mở trình duyệt tại: `http://127.0.0.1:8010`

Chạy toàn bộ unit test & API integration test:

```powershell
python -m pytest NumberMatchStudio/tests -v
```

## 2. Cấu trúc dự án

- `app/engine/board_manager.py` (`BoardManager`): Quản lý bảng số, kiểm tra hợp lệ, parse văn bản (`.` là ô trống), xóa hàng trống hoàn toàn.
- `app/engine/pair_validator.py` (`PairValidator`): Kiểm tra `a == b` hoặc `a + b == 10`.
- `app/engine/connection_validator.py` (`ConnectionValidator`): Kiểm tra kết nối ngang, dọc, 2 đường chéo và nối cuối hàng → đầu hàng tiếp theo qua các ô trống.
- `app/engine/pair_finder.py` (`PairFinder`): Tìm toàn bộ cặp hợp lệ và thống kê hướng kết nối.
- `app/engine/number_appender.py` (`NumberAppender`): Thu thập số **từ dưới lên trên, trái sang phải**, bỏ qua ô đã xóa và nối từ các ô trống tiếp sau số cuối cùng.
- `app/engine/score_manager.py` (`ScoreManager`): Tính điểm cấu hình độc lập theo từng màn (`standard`, `flat`, `custom_weighted`).
- `app/engine/hint_manager.py` (`HintManager`): Gợi ý cặp hợp lệ (không tự xóa), đề xuất thêm số khi hết cặp, hỗ trợ giới hạn gợi ý & trừ điểm.
- `app/engine/level_manager.py` (`LevelManager`): Tạo, sửa, sao chép, xóa, xuất/nhập JSON màn chơi trong `data/levels/`.
- `app/engine/puzzle_solver.py` (`PuzzleSolver`): Backtracking + DFS + Memoization + State Hashing + Parity/Bound Pruning + giới hạn tài nguyên (`max_states`, `timeout_seconds`), hỗ trợ tối ưu `fewest_adds`, `fewest_moves`, `highest_score`, `first_found`.
- `app/engine/solution_player.py` (`SolutionPlayer`): Điều hướng lịch sử lời giải từng bước (`next`, `prev`, `reset`, `jump_to`, `auto-play`).
- `app/main.py` & `app/static/`: FastAPI REST API và giao diện web responsive cho máy tính & điện thoại.

## 3. Hướng dẫn nhanh

### Tạo màn chơi (Level Creator)
1. Mở tab **Tạo màn chơi**, chọn **+ Tạo mới** hoặc chọn 1 trong 4 màn mẫu (`level-1`..`level-4`).
2. Nhấn vào ô bất kỳ rồi bấm phím số `1–9` hoặc dùng bàn phím nhanh; nhấn `.` để xóa ô. Dùng `+ Hàng`, `- Hàng`, `+ Cột`, `- Cột` để đổi kích thước.
3. Cấu hình `ID`, `Tên màn chơi`, `Thêm số tối đa`, `Giới hạn gợi ý` và thông số điểm riêng.
4. Nhấn **Lưu màn chơi**, **Chạy thử màn chơi** (chơi trực tiếp theo đúng luật không Undo), hoặc **Kiểm tra lời giải (Solver)**.
5. Hỗ trợ **Sao chép**, **Xóa**, **Xuất JSON** và **Nhập JSON**.

### Giải dữ liệu (Puzzle Solver)
1. Mở tab **Giải dữ liệu**.
2. Nhập bảng bằng **Lưới trực tiếp**, **Văn bản** (ví dụ `2..3` xuống dòng `1..4`), hoặc **JSON** / màn chơi đã lưu.
3. Nhấn **Phân tích dữ liệu** để xem số lượng số còn lại, ô trống, số lần thêm còn lại và danh sách toàn bộ cặp hợp lệ.
4. Chọn mục tiêu tối ưu (`fewest_adds`, `fewest_moves`, `highest_score`, `first_found`) rồi nhấn **Tìm lời giải (Solve)**.
5. Dùng **Trình phát từng bước** (`Đặt lại`, `Bước trước`, `Chạy tự động`, `Tạm dừng`, `Bước tiếp`) để theo dõi toàn bộ quá trình giải.
