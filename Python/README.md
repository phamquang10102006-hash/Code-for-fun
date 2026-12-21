# Hướng dẫn Trò chơi Clicker (Python)

Trò chơi mô phỏng dạng **Clicker / Idle** viết bằng Python sử dụng giao diện đồ họa `tkinter` (tích hợp sẵn trong Python, không cần cài thư viện ngoài).

---

## 1. Yêu cầu & Cách chạy

- **Yêu cầu**: Python `>= 3.10` có `tkinter`.
  - **Windows / macOS**: `tkinter` đã có sẵn khi cài Python.
  - **Ubuntu / Debian / WSL**: nếu thiếu `tkinter`, cài thêm `sudo apt install -y python3-tk`.
- **Cách chạy**:
  ```powershell
  # Chạy trực tiếp từ thư mục gốc Code-for-fun
  python Python\clicker_game.py

  # Hoặc chạy qua trình chọn Run
  python Run\run.py py clicker_game
  ```

---

## 2. Cơ chế hoạt động

- **Kiếm tiền bằng Click**:
  - Khởi đầu mỗi click nhận `1` đơn vị tiền tệ (`click_power = 1`) và thu nhập tự động là `0 / giây`.
  - Có thể bấm nút **CLICK** trên màn hình hoặc nhấn phím **Space**.
- **Nâng cấp Nút Click**:
  - Mỗi lần nâng cấp sẽ tăng tiền gốc nhận được cho mỗi click (cấp 1 `+1`, cấp 2 `+2`, cấp 3 `+3`,...) và tăng giá cho lần nâng tiếp theo.
- **Nâng cấp Tự động / giây**:
  - Tự động cộng tiền mỗi `1` giây.
  - Tiền cộng thêm tăng dần và cộng dồn sau mỗi lần nâng (lần 1 `+1` thành `1/giây`, lần 2 `+2` thành `3/giây`, lần 3 `+3` thành `6/giây`,...) và giá nâng cấp cũng tăng theo.
- **Tái sinh (Rebirth)**:
  - Mở khóa khi **Nâng cấp Nút Click đạt `Lv.100`**:
    - Đạt `Lv.100` nhận được `1` xu tái sinh.
    - Mỗi cấp thêm sau `Lv.100` nhận thêm `+1` xu tái sinh (`Lv.101` = `2` xu, `Lv.102` = `3` xu,...).
  - Mỗi **`1` xu tái sinh** tăng thêm **`+x0.1`** hệ số nhân tiền (`x1.0` → `x1.1` → `x1.2`...) cho cả tiền click và tiền tự động mỗi giây.
  - Khi bấm **Tái sinh**, toàn bộ tiền và cấp độ nâng cấp được đặt lại về ban đầu, chỉ **giữ lại xu tái sinh** (và số lần tái sinh).

---

## 3. Lưu tiến trình & Chơi lại

- Tiến trình được lưu tự động vào tệp `Python/clicker_save.json` (tự tạo trên máy khi chơi, được `.gitignore` bỏ qua để không đẩy tiến trình cá nhân lên Git):
  - Tự động lưu mỗi `5` giây.
  - Lưu ngay khi mua nâng cấp, khi tái sinh, khi bấm nút **Lưu game**, hoặc khi đóng cửa sổ trò chơi.
- Khi mở lại game, hệ thống tự động nạp lại toàn bộ tiền, cấp nâng cấp và xu tái sinh đã lưu.
- Nút **Chơi lại (Reset)** dùng để xóa sạch toàn bộ tiến trình (kể cả xu tái sinh) và bắt đầu mới sau khi xác nhận.
