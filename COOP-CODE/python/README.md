# Công cụ phụ trợ & Web UI Python (`COOP-CODE/python`)

## Cài đặt phụ thuộc
*(Nếu máy đã có sẵn `psycopg[binary]`, `python-dotenv`, `fastapi`, `uvicorn`, `python-multipart` thì có thể chạy ngay.)*

```powershell
cd COOP-CODE
pip install -r python\requirements.txt
```

## Khởi chạy Web UI (FastAPI)
```powershell
cd COOP-CODE
.\run_web.bat
# Hoặc chạy trực tiếp:
python python\main.py web --host 127.0.0.1 --port 8000
```
Sau đó mở trình duyệt tại: `http://127.0.0.1:8000`

## Chạy ở chế độ menu tương tác CLI
```powershell
cd COOP-CODE
python python\main.py
```

## Chạy nhanh qua tham số CLI
```powershell
# 1. Kiểm tra kết nối & thống kê PostgreSQL
python python\main.py check

# 2. Xuất dữ liệu ra JSON / CSV (mặc định lưu vào COOP-CODE/data/)
python python\main.py export --format json
python python\main.py export --format csv

# 3. Nhập dữ liệu từ JSON / CSV (mode: merge hoặc replace)
python python\main.py import --format json --file data\favorites_export.json --mode merge
python python\main.py import --format csv --file data\favorites_export.csv --mode merge

# 4. Chuẩn hóa khoảng trắng & ghi chú rỗng (thêm --dry-run để xem trước)
python python\main.py normalize --dry-run
python python\main.py normalize

# 5. Dọn dẹp ghi chú trắng & (tùy chọn) xóa chỉ mục rỗng
python python\main.py clean --dry-run
python python\main.py clean --remove-empty-categories
```
