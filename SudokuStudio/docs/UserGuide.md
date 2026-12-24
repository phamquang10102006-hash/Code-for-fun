# Sudoku Studio — User Guide

## 1. Mở từ cổng `Puzzle_Game` hoặc chạy độc lập
- Tại trang tổng **Game** (`http://127.0.0.1:8000`), nhấn vào thẻ **Sudoku Studio** (`/games/sudoku/`), dùng nút **← Trang Game** để quay lại cổng tổng.
- Hoặc chạy trực tiếp tại `http://127.0.0.1:8030`.

## 2. Tạo màn (Creator)
1. Chọn kích thước **4×4 (2×2)**, **9×9 (3×3)** hoặc **16×16 (4×4, ký hiệu 1–9 và A–G)**.
2. Nhập ký hiệu trực tiếp (chuột/cảm ứng/bàn phím), bật/tắt khóa ô cố định (`isGiven`), hoặc bấm **Sinh lời giải đầy đủ** → **Tạo đề từ lời giải** (kèm kiểm tra duy nhất nghiệm).
3. Bấm **Kiểm tra & Phân tích đề** để xem số nghiệm, kỹ thuật cần dùng và độ khó từ `DifficultyAnalyzer`.
4. Lưu, sửa, sao chép, xóa hoặc Import/Export JSON (ô trống luôn dùng `null`).

## 3. Giải tự động (Solver) & Solution Player
1. Chọn kích thước rồi chọn 1 trong 3 cách nhập: **Nhập trên bảng**, **Nhập Text** (`0`/`.` cho ô trống), hoặc **Nhập JSON** (hoặc nạp từ Creator / màn đã lưu).
2. Điều chỉnh `max_states`, `timeout_seconds`, `max_solutions` rồi bấm **Giải Sudoku (Solve)**.
3. Dùng **Solution Player** (`Đặt lại`, `◀ Bước trước`, `▶ Tự động phát`, `⏸ Tạm dừng`, `Bước tiếp ▶`, tốc độ phát) để xem chi tiết ứng viên trước/sau và phân biệt bước suy luận chắc chắn vs giả thiết Backtracking.

## 4. Chơi trực tiếp (Play), Hint & Lưu tiến độ
1. Chọn màn từ danh sách (`starter-4x4`, `classic-9x9`, `challenge-16x16`...) hoặc bấm **Chơi màn đang vẽ ở Creator**.
2. Kiểm tra lỗi luôn bật: báo trùng hàng/cột/khối và sai đáp án (đề nghiệm duy nhất) hoặc lỗi khả giải CSP (đề nhiều nghiệm).
3. Bật **✎ Ghi chú** để nháp Candidate Notes (không tính điểm lỗi), hoặc bật **Hiển thị ứng viên hợp lệ tự động**.
4. Nhấn **Gợi ý (Hint)** để nhận gợi ý kèm kỹ thuật + giải thích, và nhấn **Lưu tiến độ** / **Khôi phục** để lưu riêng tiến độ chơi mà không làm thay đổi đề gốc.
