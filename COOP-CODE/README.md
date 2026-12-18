# Hệ thống Quản lý Sở thích & Tài khoản theo Chỉ mục (`COOP-CODE`)

Ứng dụng quản lý danh mục (**Chỉ mục**) và các **Thành phần** bên trong theo **2 loại**:
1. **Ghi chú (`note`)**: tên thành phần + ghi chú tùy chọn.
2. **Tài khoản (`account`)**: tên thành phần + tên đăng nhập (`username`) + mật khẩu (`password`) + ghi chú tùy chọn.

Toàn bộ hệ thống dùng chung **PostgreSQL trên Docker** (named volume bền vững, múi giờ `UTC`), cấu hình qua 1 tệp **`.env`** ở thư mục gốc, gồm:
- **C++ CLI**: ứng dụng tương tác dòng lệnh chính (`cpp/`).
- **Python CLI & Web UI (FastAPI)**: kiểm tra DB, xuất/nhập JSON/CSV, chuẩn hóa/dọn dẹp dữ liệu và giao diện Web quản lý trực quan (`python/`).

---

## 1. Yêu cầu cần cài đặt trên máy mới

Trước khi chạy dự án trên một máy khác, cần chuẩn bị:

1. **Docker & Docker Compose**
   - **Windows / macOS**: cài **Docker Desktop** (đã kèm `docker compose`).
   - **Linux**: cài `docker.io` / Docker Engine và plugin `docker-compose-plugin`.
2. **Python `>= 3.10`** (kèm `pip`)
   - Dùng cho công cụ CLI và Web UI (`psycopg[binary]`, `python-dotenv`, `fastapi`, `uvicorn`, `python-multipart` trong [python/requirements.txt](python/requirements.txt)).
3. **Trình biên dịch C++17 & CMake `>= 3.16`** (để build ứng dụng C++ CLI)
   - **Windows**: cài **Visual Studio 2022** (chọn workload *Desktop development with C++*, đã có sẵn `cl.exe` và `cmake`). Script `cpp\build.bat` tự động kích hoạt VS 2022 và tự tải `libpq` nếu máy chưa cài PostgreSQL local.
   - **Ubuntu / Debian / WSL**: cài gói:
     ```bash
     sudo apt update && sudo apt install -y build-essential cmake libpq-dev
     ```

---

## 2. Cấu trúc thư mục dự án

```text
COOP-CODE/
├── .env.example                 # Mẫu biến môi trường dùng chung
├── .gitignore
├── docker-compose.yml           # PostgreSQL 16-alpine (volume bền vững, UTC, healthcheck)
├── run_web.bat                  # Khởi chạy nhanh Web UI trên Windows
├── README.md                    # Tài liệu cài đặt & sử dụng (file này)
├── db/
│   ├── init/001_schema.sql      # Schema khởi tạo tự động khi tạo volume mới
│   └── migrations/002_item_types.sql  # Migration bổ sung cột loại ghi chú/tài khoản
├── cpp/                         # Ứng dụng C++17 CLI (tách lớp config/db, repository, ui)
│   ├── CMakeLists.txt
│   ├── build.bat
│   ├── include/
│   └── src/
├── python/                      # Công cụ phụ trợ & Web UI FastAPI
│   ├── requirements.txt
│   ├── main.py
│   └── app/
└── data/                        # Thư mục mặc định lưu tệp JSON/CSV xuất/nhập
```

---

## 3. Hướng dẫn cài đặt từng bước từ đầu

> **Lưu ý:** Tất cả các lệnh bên dưới đều giả định bạn đang đứng **bên trong thư mục `COOP-CODE`**:
> ```powershell
> cd COOP-CODE
> ```

### Bước 1: Tạo tệp cấu hình `.env`
Sao chép từ tệp mẫu `.env.example` (có thể chỉnh mật khẩu hoặc port nếu cần, giữ nguyên `TZ=UTC` và `PGTZ=UTC`):

- **Windows (PowerShell)**:
  ```powershell
  Copy-Item .env.example .env
  ```
- **Linux / macOS / WSL**:
  ```bash
  cp .env.example .env
  ```

### Bước 2: Khởi động PostgreSQL trên Docker
Mở **Docker Desktop** (nếu dùng Windows/macOS), sau đó chạy:

```powershell
docker compose up -d
docker compose ps
```

Khi tạo volume mới lần đầu, PostgreSQL tự động chạy `db/init/001_schema.sql` để tạo 2 bảng `categories` và `favorite_items` (múi giờ `UTC`).

*(Chỉ cần nếu bạn đang nâng cấp từ volume cũ trước đây chưa có 2 loại thành phần:)*
```powershell
Get-Content db\migrations\002_item_types.sql -Raw | docker exec -i coop_favorites_postgres psql -U favorites_user -d favorites_db
```

### Bước 3: Cài đặt thư viện Python
Khuyên tạo môi trường ảo `.venv` để không ảnh hưởng Python hệ thống:

- **Windows (PowerShell)**:
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r python\requirements.txt
  ```
  *(Nếu PowerShell chặn `Activate.ps1`, có thể cài trực tiếp bằng `.\.venv\Scripts\python.exe -m pip install -r python\requirements.txt` hoặc dùng Python hệ thống `pip install -r python\requirements.txt`.)*

- **Linux / macOS / WSL**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r python/requirements.txt
  ```

Kiểm tra kết nối tới PostgreSQL:
```powershell
python python\main.py check
```

### Bước 4: Build ứng dụng C++ CLI
- **Windows**:
  ```powershell
  .\cpp\build.bat
  ```
  *(Lần đầu script tự tải bộ `libpq` chính thức của PostgreSQL 16 vào `cpp\build\pgsql`, biên dịch bản `Release` và chép các DLL cần thiết sang `cpp\build\Release\`.)*

- **Linux / WSL**:
  ```bash
  cmake -S cpp -B cpp/build -DCMAKE_BUILD_TYPE=Release
  cmake --build cpp/build
  ```

---

## 4. Cách sử dụng

### Cách A: Dùng Web UI (khuyên dùng)
- **Windows**:
  ```powershell
  .\run_web.bat
  ```
- **Mọi hệ điều hành**:
  ```powershell
  python python\main.py web --host 127.0.0.1 --port 8000
  ```
Mở trình duyệt tại: **`http://127.0.0.1:8000`**

Các tính năng trên Web UI:
- Thêm, tìm kiếm, sửa tên và xóa **Chỉ mục** (cảnh báo số thành phần sẽ xóa kèm).
- Thêm, sửa, tìm kiếm, lọc theo loại (**Ghi chú** / **Tài khoản**) và xóa **Thành phần**.
- Với loại **Tài khoản**: ẩn mật khẩu mặc định, hỗ trợ nút **Hiện/Ẩn** và **Copy** nhanh username/password.
- Tải xuống **Xuất JSON** / **Xuất CSV**, **Nhập File** (`merge` / `replace`), và **Chuẩn hóa / Dọn dẹp** dữ liệu (`dry-run` hoặc áp dụng).

### Cách B: Dùng ứng dụng C++ CLI
- **Windows**: `.\cpp\build\Release\favorites_app.exe`
- **Linux / WSL**: `./cpp/build/favorites_app`

Luồng menu:
- `1`: Thêm chỉ mục mới
- `2`: Sửa tên chỉ mục
- `3`: Xem 1 chỉ mục nhất định → `3.1` Xem thành phần, `3.2` Thêm thành phần (`1 = Ghi chú`, `2 = Tài khoản`), `3.3` Sửa thành phần, `3.4` Xóa thành phần, `3.0` Quay lại
- `4`: Xóa chỉ mục (có xác nhận trước khi xóa)
- `0`: Thoát

### Cách C: Dùng công cụ Python CLI
```powershell
python python\main.py                  # Mở menu tương tác
python python\main.py check            # Kiểm tra kết nối & thống kê DB
python python\main.py export --format json
python python\main.py export --format csv
python python\main.py import --format json --file data\favorites_export.json --mode merge
python python\main.py normalize --dry-run
python python\main.py clean --remove-empty-categories --dry-run
```

---

## 5. Xử lý lỗi thường gặp
- **`no configuration file provided: not found` khi chạy `docker compose up -d`**: Bạn chưa `cd COOP-CODE` vào đúng thư mục chứa `docker-compose.yml`.
- **Không kết nối được `localhost:5432`**: Kiểm tra Docker Desktop đã chạy chưa và kiểm tra `docker compose ps` xem container `coop_favorites_postgres` đã ở trạng thái `healthy` chưa.
- **Cổng `5432` bị trùng trên máy**: Đổi `POSTGRES_PORT=5433` trong tệp `.env` rồi chạy lại `docker compose up -d`.
- **Dừng / bật lại container có mất dữ liệu không?**: Không, dữ liệu lưu trong Docker named volume `coop_favorites_pg_data` (chỉ mất nếu bạn cố tình chạy `docker compose down -v`).
