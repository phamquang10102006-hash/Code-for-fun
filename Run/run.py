import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
C_DIR = ROOT_DIR / "C"
CPP_DIR = ROOT_DIR / "C++"
CS_DIR = ROOT_DIR / "C#"
PY_DIR = ROOT_DIR / "Python"
JAVA_DIR = ROOT_DIR / "Java"
JAVA_BUILD_DIR = JAVA_DIR / ".build"

IGNORED_DIRS = {".git", ".vs", "__pycache__", "bin", "obj", ".runner_build", ".build"}


def configure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")


def read_choice(prompt: str) -> str | None:
    try:
        return input(prompt).lstrip("\ufeff").strip()
    except EOFError:
        return None


def find_vcvars64() -> Path | None:
    if os.name != "nt":
        return None
    candidates = []
    for base in [
        Path(r"C:\Program Files\Microsoft Visual Studio"),
        Path(r"C:\Program Files (x86)\Microsoft Visual Studio"),
    ]:
        if not base.exists():
            continue
        for year_dir in sorted(base.iterdir(), reverse=True):
            if not year_dir.is_dir():
                continue
            for edition_dir in year_dir.iterdir():
                vcvars = edition_dir / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
                if vcvars.is_file():
                    candidates.append(vcvars)
    return candidates[0] if candidates else None


def is_ignored(path: Path, base_dir: Path) -> bool:
    rel_parts = path.relative_to(base_dir).parts
    return any(part in IGNORED_DIRS for part in rel_parts)


def needs_rebuild(outputs: list[Path], inputs: list[Path]) -> bool:
    for out in outputs:
        if not out.exists():
            return True
    existing_inputs = [inp for inp in inputs if inp.exists()]
    if not existing_inputs:
        return False
    oldest_out = min(out.stat().st_mtime for out in outputs)
    newest_in = max(inp.stat().st_mtime for inp in existing_inputs)
    return newest_in > oldest_out


def discover_c_files() -> list[Path]:
    if not C_DIR.exists():
        return []
    files = [p for p in C_DIR.rglob("*.c") if not is_ignored(p, C_DIR)]
    return sorted(files, key=lambda p: p.relative_to(C_DIR).as_posix().lower())


def discover_cpp_files() -> list[Path]:
    if not CPP_DIR.exists():
        return []
    files = []
    for ext in ("*.cpp", "*.cc", "*.cxx"):
        files.extend(p for p in CPP_DIR.rglob(ext) if not is_ignored(p, CPP_DIR))
    return sorted(files, key=lambda p: p.relative_to(CPP_DIR).as_posix().lower())


def get_csproj_compile_info(csproj: Path) -> tuple[bool, list[Path], bool, list[Path]]:
    """Return (uses_default_globbing, explicit_cs_files, is_library, project_refs)."""
    default_items = True
    is_library = False
    explicit_files: list[Path] = []
    project_refs: list[Path] = []
    try:
        root = ET.parse(csproj).getroot()
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "EnableDefaultCompileItems" and elem.text and elem.text.strip().lower() == "false":
                default_items = False
            elif tag == "OutputType" and elem.text and elem.text.strip().lower() == "library":
                is_library = True
            elif tag == "Compile":
                inc = elem.attrib.get("Include")
                if inc:
                    explicit_files.append((csproj.parent / inc).resolve())
            elif tag == "ProjectReference":
                inc = elem.attrib.get("Include")
                if inc:
                    project_refs.append((csproj.parent / inc).resolve())
    except ET.ParseError:
        pass
    return default_items, explicit_files, is_library, project_refs


def discover_csharp_targets() -> list[tuple[str, Path]]:
    """Return list of ('csproj', path) or ('cs', path) for runnable C# targets."""
    if not CS_DIR.exists():
        return []

    projs = sorted(
        (p for p in CS_DIR.rglob("*.csproj") if not is_ignored(p, CS_DIR)),
        key=lambda p: p.relative_to(CS_DIR).as_posix().lower(),
    )

    covered_dirs: list[Path] = []
    covered_files: set[Path] = set()
    targets: list[tuple[str, Path]] = []

    for proj in projs:
        default_items, explicit_files, is_library, _ = get_csproj_compile_info(proj)
        if default_items:
            covered_dirs.append(proj.parent.resolve())
        else:
            covered_files.update(explicit_files)
        if not is_library:
            targets.append(("csproj", proj))

    standalone_cs = []
    for cs in CS_DIR.rglob("*.cs"):
        if is_ignored(cs, CS_DIR):
            continue
        cs_resolved = cs.resolve()
        if cs_resolved in covered_files:
            continue
        if any(proj_dir == cs_resolved.parent or proj_dir in cs_resolved.parents for proj_dir in covered_dirs):
            continue
        standalone_cs.append(cs)

    for cs in sorted(standalone_cs, key=lambda p: p.relative_to(CS_DIR).as_posix().lower()):
        targets.append(("cs", cs))

    return targets


def discover_python_files() -> list[Path]:
    if not PY_DIR.exists():
        return []
    files = [
        p
        for p in PY_DIR.rglob("*.py")
        if not is_ignored(p, PY_DIR) and p.name != "input_framework.py"
    ]
    return sorted(files, key=lambda p: p.relative_to(PY_DIR).as_posix().lower())


def java_has_main(src: Path) -> bool:
    try:
        text = src.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return bool(re.search(r"\bmain\s*\(", text))


def discover_java_files() -> list[Path]:
    if not JAVA_DIR.exists():
        return []
    files = [
        p
        for p in JAVA_DIR.rglob("*.java")
        if not is_ignored(p, JAVA_DIR) and java_has_main(p)
    ]
    return sorted(files, key=lambda p: p.relative_to(JAVA_DIR).as_posix().lower())


def exe_path_for(src: Path) -> Path:
    return src.with_suffix(".exe" if os.name == "nt" else "")


def compile_c_file(src: Path, force: bool = False) -> Path | None:
    exe = exe_path_for(src)
    headers = [h for h in C_DIR.rglob("*.h") if not is_ignored(h, C_DIR)]
    if not force and not needs_rebuild([exe], [src] + headers):
        return exe

    print(f"Đang biên dịch C: {src.relative_to(ROOT_DIR)}...")
    gcc = shutil.which("gcc")
    clang = shutil.which("clang")

    if gcc:
        cmd = [gcc, "-O2", "-std=c11", "-Wall", "-Wextra", str(src), "-o", str(exe)]
        res = subprocess.run(cmd, cwd=src.parent)
        return exe if res.returncode == 0 else None

    if clang:
        cmd = [clang, "-O2", "-std=c11", "-Wall", "-Wextra", str(src), "-o", str(exe)]
        res = subprocess.run(cmd, cwd=src.parent)
        return exe if res.returncode == 0 else None

    obj_path = src.with_suffix(".obj")
    if shutil.which("cl"):
        cmd = ["cl", "/nologo", "/O2", "/W4", "/utf-8", "/std:c11", f"/Fo:{obj_path}", f"/Fe:{exe}", str(src)]
        res = subprocess.run(cmd, cwd=src.parent)
        obj_path.unlink(missing_ok=True)
        return exe if res.returncode == 0 else None

    vcvars = find_vcvars64()
    if vcvars:
        full_cmd = (
            f'call "{vcvars}" >nul && '
            f'cl /nologo /O2 /W4 /utf-8 /std:c11 /Fo:"{obj_path}" /Fe:"{exe}" "{src}"'
        )
        res = subprocess.run(full_cmd, shell=True, cwd=src.parent)
        obj_path.unlink(missing_ok=True)
        return exe if res.returncode == 0 else None

    print("Không tìm thấy trình biên dịch C (gcc, clang hoặc MSVC cl)!")
    return None


def compile_cpp_file(src: Path, force: bool = False) -> Path | None:
    exe = exe_path_for(src)
    headers = []
    for ext in ("*.h", "*.hpp"):
        headers.extend(h for h in CPP_DIR.rglob(ext) if not is_ignored(h, CPP_DIR))
    if not force and not needs_rebuild([exe], [src] + headers):
        return exe

    print(f"Đang biên dịch C++: {src.relative_to(ROOT_DIR)}...")
    gpp = shutil.which("g++")
    clangpp = shutil.which("clang++")

    if gpp:
        cmd = [gpp, "-O2", "-std=c++17", "-Wall", "-Wextra", str(src), "-o", str(exe)]
        res = subprocess.run(cmd, cwd=src.parent)
        return exe if res.returncode == 0 else None

    if clangpp:
        cmd = [clangpp, "-O2", "-std=c++17", "-Wall", "-Wextra", str(src), "-o", str(exe)]
        res = subprocess.run(cmd, cwd=src.parent)
        return exe if res.returncode == 0 else None

    obj_path = src.with_suffix(".obj")
    if shutil.which("cl"):
        cmd = ["cl", "/nologo", "/O2", "/W4", "/EHsc", "/utf-8", "/std:c++17", f"/Fo:{obj_path}", f"/Fe:{exe}", str(src)]
        res = subprocess.run(cmd, cwd=src.parent)
        obj_path.unlink(missing_ok=True)
        return exe if res.returncode == 0 else None

    vcvars = find_vcvars64()
    if vcvars:
        full_cmd = (
            f'call "{vcvars}" >nul && '
            f'cl /nologo /O2 /W4 /EHsc /utf-8 /std:c++17 /Fo:"{obj_path}" /Fe:"{exe}" "{src}"'
        )
        res = subprocess.run(full_cmd, shell=True, cwd=src.parent)
        obj_path.unlink(missing_ok=True)
        return exe if res.returncode == 0 else None

    print("Không tìm thấy trình biên dịch C++ (g++, clang++ hoặc MSVC cl)!")
    return None


def parse_csproj_info(csproj: Path) -> tuple[str, str]:
    tfm = "net8.0"
    asm_name = csproj.stem
    try:
        root = ET.parse(csproj).getroot()
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "TargetFramework" and elem.text:
                tfm = elem.text.strip()
            elif tag == "AssemblyName" and elem.text:
                asm_name = elem.text.strip()
    except ET.ParseError:
        pass
    return tfm, asm_name


def compile_csproj(csproj: Path, force: bool = False) -> Path | None:
    if not shutil.which("dotnet"):
        print("Không tìm thấy .NET SDK (dotnet)!")
        return None

    tfm, asm_name = parse_csproj_info(csproj)
    dll_path = csproj.parent / "bin" / "Release" / tfm / f"{asm_name}.dll"
    default_items, explicit_files, _, project_refs = get_csproj_compile_info(csproj)
    if default_items:
        inputs = [csproj] + [p for p in csproj.parent.rglob("*.cs") if not is_ignored(p, csproj.parent)]
    else:
        inputs = [csproj] + explicit_files
    for ref in project_refs:
        if ref.exists():
            inputs.append(ref)
            inputs.extend(p for p in ref.parent.rglob("*.cs") if not is_ignored(p, ref.parent))

    if not force and not needs_rebuild([dll_path], inputs):
        return dll_path

    print(f"Đang biên dịch C#: {csproj.relative_to(ROOT_DIR)}...")
    cmd = ["dotnet", "build", str(csproj), "-c", "Release", "--nologo"]
    assets_file = csproj.parent / "obj" / "project.assets.json"
    if assets_file.exists():
        cmd.append("--no-restore")
    res = subprocess.run(cmd, cwd=csproj.parent)
    if res.returncode != 0 and "--no-restore" in cmd:
        cmd.remove("--no-restore")
        res = subprocess.run(cmd, cwd=csproj.parent)

    return dll_path if res.returncode == 0 and dll_path.exists() else None


def ensure_standalone_csproj(cs_file: Path) -> Path:
    rel = cs_file.relative_to(CS_DIR)
    safe_name = "_".join(rel.with_suffix("").parts)
    build_dir = CS_DIR / ".runner_build" / safe_name
    build_dir.mkdir(parents=True, exist_ok=True)
    csproj = build_dir / f"{safe_name}.csproj"
    input_fw_proj = CS_DIR / "InputFramework" / "InputFramework.csproj"
    ref_block = ""
    if input_fw_proj.is_file():
        ref_block = f'  <ItemGroup>\n    <ProjectReference Include="{input_fw_proj}" />\n  </ItemGroup>\n'
    content = (
        '<Project Sdk="Microsoft.NET.Sdk">\n'
        "  <PropertyGroup>\n"
        "    <OutputType>Exe</OutputType>\n"
        "    <TargetFramework>net8.0</TargetFramework>\n"
        "    <ImplicitUsings>enable</ImplicitUsings>\n"
        "    <Nullable>enable</Nullable>\n"
        "    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>\n"
        "    <EnableSourceControlManagerQueries>false</EnableSourceControlManagerQueries>\n"
        "    <NuGetAudit>false</NuGetAudit>\n"
        "  </PropertyGroup>\n"
        "  <ItemGroup>\n"
        f'    <Compile Include="{cs_file}" />\n'
        "  </ItemGroup>\n"
        f"{ref_block}"
        "</Project>\n"
    )
    if not csproj.exists() or csproj.read_text(encoding="utf-8") != content:
        csproj.write_text(content, encoding="utf-8")
    return csproj


def compile_csharp_target(kind: str, path: Path, force: bool = False) -> Path | None:
    if kind == "csproj":
        return compile_csproj(path, force=force)
    csproj = ensure_standalone_csproj(path)
    if not shutil.which("dotnet"):
        print("Không tìm thấy .NET SDK (dotnet)!")
        return None
    tfm, asm_name = parse_csproj_info(csproj)
    dll_path = csproj.parent / "bin" / "Release" / tfm / f"{asm_name}.dll"
    if not force and not needs_rebuild([dll_path], [path, csproj]):
        return dll_path

    print(f"Đang biên dịch C#: {path.relative_to(ROOT_DIR)}...")
    cmd = ["dotnet", "build", str(csproj), "-c", "Release", "--nologo"]
    assets_file = csproj.parent / "obj" / "project.assets.json"
    if assets_file.exists():
        cmd.append("--no-restore")
    res = subprocess.run(cmd, cwd=csproj.parent)
    return dll_path if res.returncode == 0 and dll_path.exists() else None


def run_c_file(src: Path) -> int:
    exe = compile_c_file(src)
    if not exe:
        return 1
    print()
    return subprocess.run([str(exe)], cwd=src.parent).returncode


def run_cpp_file(src: Path) -> int:
    exe = compile_cpp_file(src)
    if not exe:
        return 1
    print()
    return subprocess.run([str(exe)], cwd=src.parent).returncode


def run_csharp_target(kind: str, path: Path) -> int:
    dll = compile_csharp_target(kind, path)
    if not dll:
        return 1
    print()
    return subprocess.run(["dotnet", str(dll)], cwd=path.parent).returncode


def run_python_file(src: Path) -> int:
    print()
    return subprocess.run([sys.executable, str(src)], cwd=src.parent).returncode


def find_java_tool(tool_name: str) -> str | None:
    exe_name = f"{tool_name}.exe" if os.name == "nt" else tool_name
    javac_name = "javac.exe" if os.name == "nt" else "javac"
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        cand = Path(java_home) / "bin" / exe_name
        javac_cand = Path(java_home) / "bin" / javac_name
        if cand.is_file() and javac_cand.is_file():
            return str(cand)
    if os.name == "nt":
        java_root = Path(r"C:\Program Files\Java")
        if java_root.exists():
            jdks = [
                d
                for d in java_root.iterdir()
                if d.is_dir() and (d / "bin" / javac_name).is_file() and (d / "bin" / exe_name).is_file()
            ]
            for jdk in sorted(jdks, key=lambda p: p.name.lower(), reverse=True):
                return str(jdk / "bin" / exe_name)
    found = shutil.which(tool_name)
    if found:
        return found
    return None


def parse_java_main_class(src: Path) -> str:
    try:
        text = src.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"^\s*package\s+([a-zA-Z_][\w.]*)\s*;", text, re.MULTILINE)
        if m:
            return f"{m.group(1)}.{src.stem}"
    except OSError:
        pass
    return src.stem


def compile_java_file(src: Path, force: bool = False) -> str | None:
    javac = find_java_tool("javac")
    if not javac:
        print("Không tìm thấy trình biên dịch Java (javac)!")
        return None

    main_class = parse_java_main_class(src)
    class_file = JAVA_BUILD_DIR / (main_class.replace(".", "/") + ".class")
    helper = JAVA_DIR / "InputFramework.java"
    inputs = [src] + ([helper] if helper.exists() else [])

    if not force and not needs_rebuild([class_file], inputs):
        return main_class

    JAVA_BUILD_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Đang biên dịch Java: {src.relative_to(ROOT_DIR)}...")
    cmd = [
        javac,
        "-encoding",
        "UTF-8",
        "-sourcepath",
        str(JAVA_DIR),
        "-d",
        str(JAVA_BUILD_DIR),
        str(src),
    ]
    res = subprocess.run(cmd, cwd=src.parent)
    return main_class if res.returncode == 0 and class_file.exists() else None


def run_java_file(src: Path) -> int:
    java_bin = find_java_tool("java")
    if not java_bin:
        print("Không tìm thấy Java Runtime (java)!")
        return 1
    main_class = compile_java_file(src)
    if not main_class:
        return 1
    print()
    cmd = [
        java_bin,
        "-Dfile.encoding=UTF-8",
        "-Dsun.stdout.encoding=UTF-8",
        "-Dsun.stderr.encoding=UTF-8",
        "-cp",
        str(JAVA_BUILD_DIR),
        main_class,
    ]
    return subprocess.run(cmd, cwd=src.parent).returncode


def choose_and_run_c(target_filter: str | None = None) -> int:
    files = discover_c_files()
    if not files:
        print("\nKhông tìm thấy file .c nào trong thư mục C/!")
        return 1
    if target_filter:
        matched = [f for f in files if target_filter in f.relative_to(C_DIR).as_posix().lower()]
        if len(matched) == 1:
            return run_c_file(matched[0])
        if len(files) == 1 and target_filter in {"c", "1"}:
            return run_c_file(files[0])

    while True:
        print("\n--- DANH SÁCH FILE C (C/) ---")
        for idx, f in enumerate(files, 1):
            print(f"{idx}. {f.relative_to(C_DIR).as_posix()}")
        print("0. Quay lại")

        raw = read_choice(f"Chọn bài muốn chạy (0..{len(files)}): ")
        if raw is None or raw == "0":
            return 0
        if raw.isdigit() and 1 <= int(raw) <= len(files):
            run_c_file(files[int(raw) - 1])
        else:
            print("Lựa chọn không hợp lệ!")


def choose_and_run_cpp(target_filter: str | None = None) -> int:
    files = discover_cpp_files()
    if not files:
        print("\nKhông tìm thấy file .cpp nào trong thư mục C++/!")
        return 1
    if target_filter:
        matched = [f for f in files if target_filter in f.relative_to(CPP_DIR).as_posix().lower()]
        if len(matched) == 1:
            return run_cpp_file(matched[0])
        if len(files) == 1 and target_filter in {"cpp", "c++", "2"}:
            return run_cpp_file(files[0])

    while True:
        print("\n--- DANH SÁCH FILE C++ (C++/) ---")
        for idx, f in enumerate(files, 1):
            print(f"{idx}. {f.relative_to(CPP_DIR).as_posix()}")
        print("0. Quay lại")

        raw = read_choice(f"Chọn bài muốn chạy (0..{len(files)}): ")
        if raw is None or raw == "0":
            return 0
        if raw.isdigit() and 1 <= int(raw) <= len(files):
            run_cpp_file(files[int(raw) - 1])
        else:
            print("Lựa chọn không hợp lệ!")


def choose_and_run_csharp(target_filter: str | None = None) -> int:
    targets = discover_csharp_targets()
    if not targets:
        print("\nKhông tìm thấy project .csproj hoặc file .cs nào trong thư mục C#/!")
        return 1
    if target_filter:
        matched = [t for t in targets if target_filter in t[1].relative_to(CS_DIR).as_posix().lower()]
        if len(matched) == 1:
            return run_csharp_target(*matched[0])
        if len(targets) == 1 and target_filter in {"cs", "c#", "csharp", "3"}:
            return run_csharp_target(*targets[0])

    while True:
        print("\n--- DANH SÁCH BÀI / PROJECT C# (C#/) ---")
        for idx, (kind, p) in enumerate(targets, 1):
            label = "[Project]" if kind == "csproj" else "[File]"
            print(f"{idx}. {label} {p.relative_to(CS_DIR).as_posix()}")
        print("0. Quay lại")

        raw = read_choice(f"Chọn bài muốn chạy (0..{len(targets)}): ")
        if raw is None or raw == "0":
            return 0
        if raw.isdigit() and 1 <= int(raw) <= len(targets):
            run_csharp_target(*targets[int(raw) - 1])
        else:
            print("Lựa chọn không hợp lệ!")


def choose_and_run_python(target_filter: str | None = None) -> int:
    files = discover_python_files()
    if not files:
        print("\nKhông tìm thấy file .py nào trong thư mục Python/!")
        return 1
    if target_filter:
        matched = [f for f in files if target_filter in f.relative_to(PY_DIR).as_posix().lower()]
        if len(matched) == 1:
            return run_python_file(matched[0])
        if len(files) == 1 and target_filter in {"py", "python", "4"}:
            return run_python_file(files[0])

    while True:
        print("\n--- DANH SÁCH FILE PYTHON (Python/) ---")
        for idx, f in enumerate(files, 1):
            print(f"{idx}. {f.relative_to(PY_DIR).as_posix()}")
        print("0. Quay lại")

        raw = read_choice(f"Chọn bài muốn chạy (0..{len(files)}): ")
        if raw is None or raw == "0":
            return 0
        if raw.isdigit() and 1 <= int(raw) <= len(files):
            run_python_file(files[int(raw) - 1])
        else:
            print("Lựa chọn không hợp lệ!")


def choose_and_run_java(target_filter: str | None = None) -> int:
    files = discover_java_files()
    if not files:
        print("\nKhông tìm thấy file .java có hàm main nào trong thư mục Java/!")
        return 1
    if target_filter:
        matched = [f for f in files if target_filter in f.relative_to(JAVA_DIR).as_posix().lower()]
        if len(matched) == 1:
            return run_java_file(matched[0])
        if len(files) == 1 and target_filter in {"java", "5"}:
            return run_java_file(files[0])

    while True:
        print("\n--- DANH SÁCH FILE JAVA (Java/) ---")
        for idx, f in enumerate(files, 1):
            print(f"{idx}. {f.relative_to(JAVA_DIR).as_posix()}")
        print("0. Quay lại")

        raw = read_choice(f"Chọn bài muốn chạy (0..{len(files)}): ")
        if raw is None or raw == "0":
            return 0
        if raw.isdigit() and 1 <= int(raw) <= len(files):
            run_java_file(files[int(raw) - 1])
        else:
            print("Lựa chọn không hợp lệ!")


def rebuild_all() -> None:
    c_files = discover_c_files()
    cpp_files = discover_cpp_files()
    cs_targets = discover_csharp_targets()
    java_files = discover_java_files()

    c_ok = sum(1 for f in c_files if compile_c_file(f, force=True) is not None)
    cpp_ok = sum(1 for f in cpp_files if compile_cpp_file(f, force=True) is not None)
    cs_ok = sum(1 for kind, p in cs_targets if compile_csharp_target(kind, p, force=True) is not None)
    py_count = len(discover_python_files())
    java_ok = sum(1 for f in java_files if compile_java_file(f, force=True) is not None)

    print("\nKết quả biên dịch toàn bộ:")
    print(f"  - C     : {c_ok}/{len(c_files)} file thành công")
    print(f"  - C++   : {cpp_ok}/{len(cpp_files)} file thành công")
    print(f"  - C#    : {cs_ok}/{len(cs_targets)} bài/project thành công")
    print(f"  - Python: {py_count} file (không cần biên dịch)")
    print(f"  - Java  : {java_ok}/{len(java_files)} file thành công")


def main() -> int:
    configure_utf8()

    if len(sys.argv) > 1:
        arg = sys.argv[1].strip().lower()
        target_arg = sys.argv[2].strip().lower() if len(sys.argv) > 2 else arg
        if arg in {"1", "c"}:
            return choose_and_run_c(target_arg)
        if arg in {"2", "cpp", "c++"}:
            return choose_and_run_cpp(target_arg)
        if arg in {"3", "cs", "c#", "csharp"}:
            return choose_and_run_csharp(target_arg)
        if arg in {"4", "py", "python"}:
            return choose_and_run_python(target_arg)
        if arg in {"5", "java"}:
            return choose_and_run_java(target_arg)
        if arg in {"6", "build", "rebuild"}:
            rebuild_all()
            return 0
        print(f"Tham số không hợp lệ: {sys.argv[1]}")
        return 1

    while True:
        c_count = len(discover_c_files())
        cpp_count = len(discover_cpp_files())
        cs_count = len(discover_csharp_targets())
        py_count = len(discover_python_files())
        java_count = len(discover_java_files())

        print("\n==================================================")
        print("          CHỌN NGÔN NGỮ CHẠY CHƯƠNG TRÌNH")
        print("==================================================")
        print(f"1. C      ({c_count} bài)")
        print(f"2. C++    ({cpp_count} bài)")
        print(f"3. C#     ({cs_count} bài/project)")
        print(f"4. Python ({py_count} bài)")
        print(f"5. Java   ({java_count} bài)")
        print("6. Biên dịch lại tất cả (C, C++, C#, Java)")
        print("0. Thoát")

        choice = read_choice("Chọn ngôn ngữ (0..6): ")
        if choice is None or choice == "0":
            print("Đã thoát trình chạy.")
            break
        if choice == "1":
            choose_and_run_c()
        elif choice == "2":
            choose_and_run_cpp()
        elif choice == "3":
            choose_and_run_csharp()
        elif choice == "4":
            choose_and_run_python()
        elif choice == "5":
            choose_and_run_java()
        elif choice == "6":
            rebuild_all()
        else:
            print("Lựa chọn không hợp lệ! Vui lòng nhập từ 0 đến 6.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
