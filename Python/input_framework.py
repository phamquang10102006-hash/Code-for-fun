from collections import deque
import sys
from typing import Callable, TypeVar

T = TypeVar("T")


def setup_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")


def _clean_input(prompt: str) -> str | None:
    try:
        return input(prompt).lstrip("\ufeff").strip()
    except EOFError:
        return None


def read_int_range(prompt: str, min_val: int, max_val: int) -> int | None:
    while True:
        raw = _clean_input(prompt)
        if raw is None:
            return None
        try:
            val = int(raw)
        except ValueError:
            print(f"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong [{min_val}, {max_val}].")
            continue
        if min_val <= val <= max_val:
            return val
        print(f"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong [{min_val}, {max_val}].")


def _read_n_tokens(prompt: str, count: int, cast: Callable[[str], T]) -> list[T] | None:
    if count == 0:
        return []
    result: list[T] = []
    if prompt:
        print(prompt, end="", flush=True)
    while len(result) < count:
        raw = _clean_input("")
        if raw is None:
            return None
        if not raw:
            continue
        for tok in raw.split():
            if len(result) >= count:
                break
            try:
                result.append(cast(tok))
            except ValueError:
                print(f"Token '{tok}' không hợp lệ! Vui lòng nhập lại {count - len(result)} phần tử còn lại:")
                break
    return result


def _read_line_tokens(prompt: str, cast: Callable[[str], T]) -> list[T] | None:
    while True:
        raw = _clean_input(prompt)
        if raw is None:
            return None
        if not raw:
            return []
        result: list[T] = []
        ok = True
        for tok in raw.split():
            try:
                result.append(cast(tok))
            except ValueError:
                print(f"Token '{tok}' không hợp lệ! Vui lòng nhập lại cả dòng.")
                ok = False
                break
        if ok:
            return result


# ==================== 1. MẢNG 1 CHIỀU ====================
def read_array_1d(cast: Callable[[str], T] = int) -> list[T]:
    n = read_int_range("Nhập số phần tử mảng 1 chiều (n >= 0): ", 0, 1_000_000)
    if n is None or n == 0:
        return []
    items = _read_n_tokens(f"Nhập {n} phần tử (cách nhau bởi dấu cách hoặc xuống dòng): ", n, cast)
    return [] if items is None else items


def print_array_1d(arr: list[T]) -> None:
    if not arr:
        print("[] (Mảng rỗng)")
        return
    print(f"[{', '.join(map(str, arr))}] (size = {len(arr)})")


# ==================== 2. MẢNG 2 CHIỀU ====================
def read_array_2d(cast: Callable[[str], T] = int) -> list[list[T]]:
    rows = read_int_range("Nhập số hàng (rows >= 1): ", 1, 10_000)
    if rows is None:
        return []
    cols = read_int_range("Nhập số cột (cols >= 1): ", 1, 10_000)
    if cols is None:
        return []

    mat: list[list[T]] = []
    for i in range(rows):
        row = _read_n_tokens(f"Nhập hàng {i + 1} ({cols} phần tử): ", cols, cast)
        if row is None:
            return []
        mat.append(row)
    return mat


def print_array_2d(mat: list[list[T]]) -> None:
    if not mat or not mat[0]:
        print("[] (Mảng 2 chiều rỗng)")
        return
    print(f"Mảng 2 chiều ({len(mat)} x {len(mat[0])}):")
    for row in mat:
        print("  " + " ".join(f"{str(val):>6}" for val in row))


# ==================== 3. LIST ====================
def read_list(cast: Callable[[str], T] = int) -> list[T]:
    items = _read_line_tokens("Nhập các phần tử của List (cách nhau bởi dấu cách, Enter trống = rỗng): ", cast)
    return [] if items is None else items


def read_list_n(cast: Callable[[str], T] = int) -> list[T]:
    n = read_int_range("Nhập số phần tử của List (n >= 0): ", 0, 1_000_000)
    if n is None or n == 0:
        return []
    items = _read_n_tokens(f"Nhập {n} phần tử cho List: ", n, cast)
    return [] if items is None else items


def print_list(lst: list[T]) -> None:
    if not lst:
        print("List: [] (rỗng)")
        return
    print(f"List (size = {len(lst)}): {' -> '.join(map(str, lst))} -> NULL")


# ==================== 4. HÀNG ĐỢI (QUEUE - deque) ====================
def read_queue(cast: Callable[[str], T] = int) -> deque[T]:
    items = _read_line_tokens(
        "Nhập các phần tử Hàng đợi từ đầu đến cuối (cách nhau bởi dấu cách, Enter trống = rỗng): ",
        cast,
    )
    return deque() if items is None else deque(items)


def read_queue_n(cast: Callable[[str], T] = int) -> deque[T]:
    n = read_int_range("Nhập số phần tử Hàng đợi (n >= 0): ", 0, 1_000_000)
    if n is None or n == 0:
        return deque()
    items = _read_n_tokens(f"Nhập {n} phần tử cho Hàng đợi: ", n, cast)
    return deque() if items is None else deque(items)


def print_queue(q: deque[T]) -> None:
    if not q:
        print("Queue: [] (rỗng)")
        return
    print(f"Queue (size = {len(q)}, front -> rear): [{' | '.join(map(str, q))}]")
