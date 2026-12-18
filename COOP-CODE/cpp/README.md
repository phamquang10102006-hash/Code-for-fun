# Ứng dụng C++ Quản lý Sở thích theo Chỉ mục (`COOP-CODE/cpp`)

## Yêu cầu trước khi build
1. PostgreSQL đang chạy trên Docker ở thư mục gốc `COOP-CODE/`:
   ```powershell
   # Nếu đang đứng sẵn ở COOP-CODE thì không cần cd COOP-CODE nữa
   docker compose up -d
   ```
2. Trình biên dịch C++17 (Visual Studio 2022 / GCC / Clang) và `CMake >= 3.16`.

## Cách build & chạy nhanh trên Windows
Đứng tại thư mục `COOP-CODE`:
```powershell
.\cpp\build.bat
```
*(Script tự kích hoạt môi trường Visual Studio 2022, tự dùng `PostgreSQL` có sẵn hoặc tải bộ `libpq` chính thức của PostgreSQL 16 vào `cpp/build/pgsql`, biên dịch `Release` và chép các DLL cần thiết sang `cpp/build/Release/`.)*

Sau khi build xong, chạy ứng dụng:
```powershell
.\cpp\build\Release\favorites_app.exe
```

## Cách build thủ công (Ubuntu / Debian / WSL)
```bash
sudo apt update && sudo apt install -y build-essential cmake libpq-dev
cd COOP-CODE/cpp
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
cd ..
./cpp/build/favorites_app
```
