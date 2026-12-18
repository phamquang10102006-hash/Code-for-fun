@echo off
setlocal
chcp 65001 >nul

set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"

set "VS_VCVARS="
set "CMAKE_GEN="
for %%Y in (2022 2019) do (
    for %%E in (Community Professional Enterprise BuildTools) do (
        if not defined VS_VCVARS if exist "C:\Program Files\Microsoft Visual Studio\%%Y\%%E\VC\Auxiliary\Build\vcvars64.bat" (
            set "VS_VCVARS=C:\Program Files\Microsoft Visual Studio\%%Y\%%E\VC\Auxiliary\Build\vcvars64.bat"
            if "%%Y"=="2022" set "CMAKE_GEN=Visual Studio 17 2022"
            if "%%Y"=="2019" set "CMAKE_GEN=Visual Studio 16 2019"
        )
    )
)

if defined VS_VCVARS (
    call "%VS_VCVARS%" >nul
)

where cmake >nul 2>nul
if errorlevel 1 (
    echo [LOI] Khong tim thay CMake. Hay mo Developer PowerShell for VS 2022 hoac cai dat CMake.
    exit /b 1
)

pushd "%SCRIPT_DIR%"

if exist "build\CMakeCache.txt" (
    findstr /C:"NMake Makefiles" "build\CMakeCache.txt" >nul 2>nul
    if not errorlevel 1 (
        rmdir /s /q "build"
    )
)
if exist "build\vcpkg-manifest-install.log" (
    del /f /q "build\CMakeCache.txt" >nul 2>nul
    if exist "build\vcpkg_installed" rmdir /s /q "build\vcpkg_installed"
)

if not defined PostgreSQL_ROOT (
    if exist "build\pgsql\include\libpq-fe.h" (
        set "PostgreSQL_ROOT=%SCRIPT_DIR%\build\pgsql"
    ) else (
        for %%V in (17 16 15 14) do (
            if not defined PostgreSQL_ROOT if exist "C:\Program Files\PostgreSQL\%%V\include\libpq-fe.h" (
                set "PostgreSQL_ROOT=C:\Program Files\PostgreSQL\%%V"
            )
        )
    )
)

if not defined PostgreSQL_ROOT (
    echo [INFO] Chua co libpq tren may. Dang tai bo thu vien PostgreSQL 16 - Windows x64...
    if not exist "build" mkdir "build"
    curl.exe -sSL "https://get.enterprisedb.com/postgresql/postgresql-16.8-1-windows-x64-binaries.zip" -o "build\pgsql16.zip"
    if errorlevel 1 (
        echo [LOI] Khong the tai PostgreSQL binaries. Hay cai PostgreSQL hoac dat bien PostgreSQL_ROOT.
        popd
        exit /b 1
    )
    tar.exe -xf "build\pgsql16.zip" -C "build" "pgsql/include" "pgsql/lib" "pgsql/bin"
    del /f /q "build\pgsql16.zip" >nul 2>nul
    if exist "build\pgsql\include\libpq-fe.h" (
        set "PostgreSQL_ROOT=%SCRIPT_DIR%\build\pgsql"
    )
)

echo [INFO] Dung PostgreSQL_ROOT=%PostgreSQL_ROOT%
if defined CMAKE_GEN (
    cmake -S . -B build -G "%CMAKE_GEN%" -A x64 -DPostgreSQL_ROOT="%PostgreSQL_ROOT%"
) else (
    cmake -S . -B build -DPostgreSQL_ROOT="%PostgreSQL_ROOT%"
)
if errorlevel 1 (
    popd
    exit /b 1
)

cmake --build build --config Release
set "BUILD_EXIT=%ERRORLEVEL%"
popd
exit /b %BUILD_EXIT%
