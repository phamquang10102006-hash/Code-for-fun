# Nonogram Studio — User Guide

## 1. Mở từ cổng `Puzzle_Game` hoặc chạy độc lập
- Trên cổng tổng **Game** (`http://127.0.0.1:8000`), nhấn vào hình đại diện hoặc tên **Nonogram** để mở `/games/nonogram/`, dùng nút **← Trang Game** để quay lại danh sách trò chơi.
- Hoặc chạy trực tiếp `NonogramStudio` tại `http://127.0.0.1:8020`.

## 2. Khu vực Tạo màn (Creator)
1. **Chọn kích thước**: Bấm nhanh preset `5×5`, `10×10`, `15×15`, `20×20`, `25×25` hoặc nhập số hàng × cột rồi bấm **Đặt kích thước**.
2. **Vẽ hình đa ô**: Chọn công cụ (`Tô đen`, `Đánh trắng`, `Xóa`, `Xoay vòng`) rồi nhấn-kéo chuột hoặc chạm-vuốt; mỗi ô chỉ đổi trạng thái một lần trong suốt một nét kéo.
3. **Gợi ý & kiểm tra**: Bảng gợi ý hàng/cột tự động cập nhật ở viền trái và viền trên; bấm **Kiểm tra lời giải & Duy nhất nghiệm** để chắc chắn màn giải được.
4. **Quản lý màn & JSON**: Hỗ trợ tìm kiếm, lọc theo độ khó, lọc theo `Pack`, đánh dấu yêu thích `★`, sao chép, xóa, xuất/nhập JSON đơn hoặc tất cả màn chơi.

## 3. Khu vực Giải dữ liệu (Solver) & Solution Player
1. Chọn một trong ba cách nhập: **Nhập thủ công** từng dòng/cột, **Dán văn bản** (`Rows:` / `Columns:`), hoặc **Nhập JSON** (`{"width", "height", "rows", "columns"}`).
2. Cấu hình giới hạn (`max_states`, `timeout_seconds`, `max_solutions`, `max_line_patterns`) rồi nhấn **Tìm lời giải (Solve)**.
3. Dùng thanh **Thu phóng** và các nút **Nghiệm 1 / Nghiệm 2** (khi có nhiều nghiệm).
4. Dùng **Solution Player** (`Đặt lại`, `◀ Bước trước`, `▶ Tự động phát`, `⏸ Tạm dừng`, `Bước tiếp ▶`) để xem từng bước suy luận logic và giả thiết Backtracking.

## 4. Khu vực Chơi (Play) & Gợi ý logic
1. Chọn màn chơi từ danh sách hoặc bấm **Chơi màn đang vẽ ở Creator**.
2. Chọn chế độ kiểm lỗi: **Puzzle Validation** *(mặc định, chấp nhận mọi nghiệm hợp lệ)* hoặc **Answer Validation** *(so sánh đáp án gốc)*.
3. Bấm **Gợi ý ô Đen / ô Trắng / Hàng/Cột** để nhận ô chắc chắn kèm giải thích lý do logic (hệ thống không đoán ngẫu nhiên).
