import sys
import time


def configure_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")


def print_complexity_and_time(time_comp: str, space_comp: str, elapsed_ns: int) -> None:
    elapsed_ms = elapsed_ns / 1_000_000.0
    elapsed_us = elapsed_ns / 1_000.0
    print("--------------------------------------------------")
    print(f"Độ phức tạp thời gian : {time_comp}")
    print(f"Độ phức tạp không gian: {space_comp}")
    print(f"Thời gian chạy        : {elapsed_ms:.4f} ms ({elapsed_us:.2f} us)")
    print("--------------------------------------------------")


def read_int_range(prompt: str, min_val: int, max_val: int) -> int | None:
    while True:
        try:
            raw = input(prompt).lstrip("\ufeff").strip()
        except EOFError:
            return None
        try:
            val = int(raw)
        except ValueError:
            print(f"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng [{min_val}, {max_val}].")
            continue
        if min_val <= val <= max_val:
            return val
        print(f"Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng [{min_val}, {max_val}].")


def read_non_neg_int(prompt: str) -> int | None:
    while True:
        try:
            raw = input(prompt).lstrip("\ufeff").strip()
        except EOFError:
            return None
        try:
            val = int(raw)
        except ValueError:
            print("Vui lòng nhập một số nguyên không âm hợp lệ!")
            continue
        if val >= 0:
            return val
        print("Vui lòng nhập một số nguyên không âm hợp lệ!")


class PascalTriangle:
    def __init__(self, n: int) -> None:
        self.n = n
        self.rows: list[list[int]] = []
        self.max_val = 1
        for i in range(n):
            row = [1] * (i + 1)
            for j in range(1, i):
                val = self.rows[i - 1][j - 1] + self.rows[i - 1][j]
                row[j] = val
                if val > self.max_val:
                    self.max_val = val
            self.rows.append(row)

    def feature_1_print(self, show_stats: bool = True) -> int:
        print(f"\n[1] TAM GIÁC PASCAL ({self.n} hàng):\n")
        start = time.perf_counter_ns()

        max_digits = len(str(self.max_val))
        slot = max_digits + 1 if (max_digits + 1) % 2 == 0 else max_digits + 2
        step = slot // 2

        lines: list[str] = []
        for i in range(self.n):
            prefix = " " * ((self.n - 1 - i) * step)
            cells = [f"{val:^{slot}}" for val in self.rows[i]]
            lines.append(prefix + "".join(cells))
        print("\n".join(lines))

        elapsed_ns = time.perf_counter_ns() - start
        if show_stats:
            print()
            print_complexity_and_time("O(n^2)", "O(n^2) (lưu tam giác & đệm chuỗi in)", elapsed_ns)
        return elapsed_ns

    def feature_2_row_sum(self, k: int, show_stats: bool = True) -> int:
        start = time.perf_counter_ns()
        row_sum = sum(self.rows[k - 1])
        elapsed_ns = time.perf_counter_ns() - start

        print(f"\n[2] Tổng các phần tử tại hàng {k} (hàng 1 là đỉnh [1]) = {row_sum}")
        if show_stats:
            print_complexity_and_time("O(k) (tối đa O(n))", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed_ns)
        return elapsed_ns

    def feature_3_count_value(self, target_l: int, show_stats: bool = True) -> int:
        start = time.perf_counter_ns()
        count = 0
        for row in self.rows:
            for val in row:
                if val == target_l:
                    count += 1
        elapsed_ns = time.perf_counter_ns() - start

        print(f"\n[3] Số lần xuất hiện của số {target_l} trong tam giác = {count}")
        if show_stats:
            print_complexity_and_time("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed_ns)
        return elapsed_ns

    def feature_4_fibonacci(self, show_stats: bool = True) -> int:
        start = time.perf_counter_ns()

        fibs: list[int] = []
        if self.max_val >= 1:
            fibs.append(1)
        a, b = 1, 2
        while b <= self.max_val:
            fibs.append(b)
            a, b = b, a + b

        fib_set = set(fibs)
        found_set: set[int] = set()
        for i in range(self.n):
            row = self.rows[i]
            for j in range(i // 2 + 1):
                val = row[j]
                if val in fib_set:
                    found_set.add(val)

        result = [f for f in fibs if f in found_set]
        elapsed_ns = time.perf_counter_ns() - start

        print("\n[4] Dãy số Fibonacci đang có trong tam giác Pascal:")
        print(f"    {', '.join(map(str, result))}  (Tổng cộng: {len(result)} số)")
        if show_stats:
            print_complexity_and_time("O(n^2) trung bình", "O(n) phụ trợ (O(n^2) lưu tam giác)", elapsed_ns)
        return elapsed_ns

    def feature_5_total_sum(self, show_stats: bool = True) -> int:
        start = time.perf_counter_ns()
        total = sum(sum(row) for row in self.rows)
        elapsed_ns = time.perf_counter_ns() - start

        print(f"\n[5] Tổng tất cả các phần tử trong tam giác Pascal = {total}")
        if show_stats:
            print_complexity_and_time("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed_ns)
        return elapsed_ns

    def feature_6_distinct_count(self, show_stats: bool = True) -> int:
        start = time.perf_counter_ns()
        unique_vals: set[int] = set()
        for i in range(self.n):
            row = self.rows[i]
            for j in range(i // 2 + 1):
                unique_vals.add(row[j])
        distinct = len(unique_vals)
        elapsed_ns = time.perf_counter_ns() - start

        print(f"\n[6] Số lượng số khác nhau tồn tại trong tam giác = {distinct}")
        if show_stats:
            print_complexity_and_time("O(n^2) trung bình", "O(n^2) phụ trợ", elapsed_ns)
        return elapsed_ns

    def feature_7_run_all(self) -> None:
        k = read_int_range(f"Nhập chỉ số hàng k cho chức năng 2 (1..{self.n}): ", 1, self.n)
        if k is None:
            return
        target_l = read_non_neg_int("Nhập số L cần đếm cho chức năng 3: ")
        if target_l is None:
            return

        print("\n=== THỰC HIỆN TOÀN BỘ TỪ 1 TỚI 6 ===")
        total_ns = 0
        total_ns += self.feature_1_print(False)
        total_ns += self.feature_2_row_sum(k, False)
        total_ns += self.feature_3_count_value(target_l, False)
        total_ns += self.feature_4_fibonacci(False)
        total_ns += self.feature_5_total_sum(False)
        total_ns += self.feature_6_distinct_count(False)

        print("\n[7] TỔNG KẾT TOÀN BỘ (1 -> 6):")
        print_complexity_and_time("O(n^2)", "O(n^2)", total_ns)


def main() -> None:
    configure_utf8()
    print("==================================================")
    print("      CHƯƠNG TRÌNH TAM GIÁC PASCAL (Python)")
    print("==================================================")

    while True:
        n = read_int_range(
            "\nNhập số hàng (chiều cao, số tầng) tam giác Pascal (>= 1, nhập 0 để thoát): ",
            0,
            5000,
        )
        if n is None or n == 0:
            print("Tạm biệt!")
            break

        build_start = time.perf_counter_ns()
        pt = PascalTriangle(n)
        build_ms = (time.perf_counter_ns() - build_start) / 1_000_000.0
        print(f"Đã khởi tạo tam giác Pascal {n} tầng (Thời gian tạo: {build_ms:.4f} ms, Độ phức tạp: O(n^2)).")

        while True:
            print(f"\n--- MENU CHỨC NĂNG (n = {n}) ---")
            print("1. In ra tam giác Pascal đúng hình tam giác")
            print("2. Tính tổng tại 1 hàng k")
            print("3. Đếm số lần xuất hiện của 1 số L")
            print("4. In ra dãy số Fibonacci đang có trong tam giác")
            print("5. Tính tổng của tam giác này")
            print("6. Số lượng số khác nhau tồn tại trong tam giác")
            print("7. Thực hiện toàn bộ từ 1 tới 6")
            print("0. Quay lại (nhập lại số hàng / thoát)")

            choice = read_int_range("Chọn chức năng (0..7): ", 0, 7)
            if choice is None:
                return

            if choice == 1:
                pt.feature_1_print()
            elif choice == 2:
                k = read_int_range(f"Nhập chỉ số hàng k (1..{n}, hàng 1 là đỉnh [1]): ", 1, n)
                if k is not None:
                    pt.feature_2_row_sum(k)
            elif choice == 3:
                target_l = read_non_neg_int("Nhập số L cần đếm: ")
                if target_l is not None:
                    pt.feature_3_count_value(target_l)
            elif choice == 4:
                pt.feature_4_fibonacci()
            elif choice == 5:
                pt.feature_5_total_sum()
            elif choice == 6:
                pt.feature_6_distinct_count()
            elif choice == 7:
                pt.feature_7_run_all()
            elif choice == 0:
                break


if __name__ == "__main__":
    main()
