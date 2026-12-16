#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <time.h>
#endif

typedef uint64_t u64;

typedef struct {
    int n;
    u64 **rows;
    u64 max_val;
} PascalTriangle;

static double get_time_ns(void) {
#ifdef _WIN32
    static LARGE_INTEGER freq = {0};
    LARGE_INTEGER counter;
    if (freq.QuadPart == 0) {
        QueryPerformanceFrequency(&freq);
    }
    QueryPerformanceCounter(&counter);
    return (double)counter.QuadPart * 1e9 / (double)freq.QuadPart;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
#endif
}

static void print_complexity_and_time(const char *time_comp, const char *space_comp, double elapsed_ns) {
    double elapsed_ms = elapsed_ns / 1e6;
    double elapsed_us = elapsed_ns / 1e3;
    printf("--------------------------------------------------\n");
    printf("Độ phức tạp thời gian : %s\n", time_comp);
    printf("Độ phức tạp không gian: %s\n", space_comp);
    printf("Thời gian chạy        : %.4f ms (%.2f us)\n", elapsed_ms, elapsed_us);
    printf("--------------------------------------------------\n");
}

static void trim_newline(char *s) {
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == '\n' || s[len - 1] == '\r')) {
        s[--len] = '\0';
    }
}

static bool read_int_range(const char *prompt, int min_val, int max_val, int *out_val) {
    char buf[128];
    while (true) {
        printf("%s", prompt);
        fflush(stdout);
        if (!fgets(buf, sizeof(buf), stdin)) {
            return false;
        }
        trim_newline(buf);

        char *p = buf;
        if ((unsigned char)p[0] == 0xEF && (unsigned char)p[1] == 0xBB && (unsigned char)p[2] == 0xBF) {
            p += 3;
        }
        while (*p && isspace((unsigned char)*p)) {
            p++;
        }
        if (*p == '\0') {
            printf("Vui lòng nhập một số nguyên hợp lệ!\n");
            continue;
        }

        errno = 0;
        char *endptr = NULL;
        long val = strtol(p, &endptr, 10);
        while (*endptr && isspace((unsigned char)*endptr)) {
            endptr++;
        }
        if (errno == ERANGE || *endptr != '\0' || val < min_val || val > max_val) {
            printf("Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng [%d, %d].\n", min_val, max_val);
            continue;
        }
        *out_val = (int)val;
        return true;
    }
}

static bool read_u64_non_neg(const char *prompt, u64 *out_val) {
    char buf[128];
    while (true) {
        printf("%s", prompt);
        fflush(stdout);
        if (!fgets(buf, sizeof(buf), stdin)) {
            return false;
        }
        trim_newline(buf);

        char *p = buf;
        if ((unsigned char)p[0] == 0xEF && (unsigned char)p[1] == 0xBB && (unsigned char)p[2] == 0xBF) {
            p += 3;
        }
        while (*p && isspace((unsigned char)*p)) {
            p++;
        }
        if (*p == '\0' || *p == '-') {
            printf("Vui lòng nhập một số nguyên không âm hợp lệ!\n");
            continue;
        }

        errno = 0;
        char *endptr = NULL;
        unsigned long long val = strtoull(p, &endptr, 10);
        while (*endptr && isspace((unsigned char)*endptr)) {
            endptr++;
        }
        if (errno == ERANGE || *endptr != '\0') {
            printf("Giá trị vượt quá phạm vi hoặc không hợp lệ! Vui lòng thử lại.\n");
            continue;
        }
        *out_val = (u64)val;
        return true;
    }
}

static PascalTriangle *create_triangle(int n) {
    PascalTriangle *pt = (PascalTriangle *)malloc(sizeof(PascalTriangle));
    if (!pt) {
        return NULL;
    }
    pt->n = n;
    pt->max_val = 1;
    pt->rows = (u64 **)malloc((size_t)n * sizeof(u64 *));
    if (!pt->rows) {
        free(pt);
        return NULL;
    }

    for (int i = 0; i < n; i++) {
        pt->rows[i] = (u64 *)malloc((size_t)(i + 1) * sizeof(u64));
        if (!pt->rows[i]) {
            for (int r = 0; r < i; r++) {
                free(pt->rows[r]);
            }
            free(pt->rows);
            free(pt);
            return NULL;
        }
        pt->rows[i][0] = 1;
        pt->rows[i][i] = 1;
        for (int j = 1; j < i; j++) {
            pt->rows[i][j] = pt->rows[i - 1][j - 1] + pt->rows[i - 1][j];
            if (pt->rows[i][j] > pt->max_val) {
                pt->max_val = pt->rows[i][j];
            }
        }
    }
    return pt;
}

static void free_triangle(PascalTriangle *pt) {
    if (!pt) {
        return;
    }
    for (int i = 0; i < pt->n; i++) {
        free(pt->rows[i]);
    }
    free(pt->rows);
    free(pt);
}

static int count_digits_u64(u64 val) {
    int digits = 1;
    while (val >= 10) {
        val /= 10;
        digits++;
    }
    return digits;
}

static void print_spaces(int count) {
    for (int i = 0; i < count; i++) {
        putchar(' ');
    }
}

static double run_feature_1(const PascalTriangle *pt, bool show_stats) {
    printf("\n[1] TAM GIÁC PASCAL (%d hàng):\n\n", pt->n);
    double start = get_time_ns();

    int max_digits = count_digits_u64(pt->max_val);
    int slot = ((max_digits + 1) % 2 == 0) ? (max_digits + 1) : (max_digits + 2);
    int step = slot / 2;

    char num_buf[32];
    for (int i = 0; i < pt->n; i++) {
        print_spaces((pt->n - 1 - i) * step);
        for (int j = 0; j <= i; j++) {
            int len = snprintf(num_buf, sizeof(num_buf), "%llu", (unsigned long long)pt->rows[i][j]);
            int left_pad = (slot - len) / 2;
            int right_pad = slot - len - left_pad;
            print_spaces(left_pad);
            fputs(num_buf, stdout);
            print_spaces(right_pad);
        }
        putchar('\n');
    }

    double elapsed = get_time_ns() - start;
    if (show_stats) {
        printf("\n");
        print_complexity_and_time("O(n^2)", "O(n^2) (lưu tam giác), O(1) phụ trợ", elapsed);
    }
    return elapsed;
}

static double run_feature_2(const PascalTriangle *pt, int k, bool show_stats) {
    double start = get_time_ns();
    u64 sum = 0;
    for (int j = 0; j < k; j++) {
        sum += pt->rows[k - 1][j];
    }
    double elapsed = get_time_ns() - start;

    printf("\n[2] Tổng các phần tử tại hàng %d (hàng 1 là đỉnh [1]) = %llu\n", k, (unsigned long long)sum);
    if (show_stats) {
        print_complexity_and_time("O(k) (tối đa O(n))", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed);
    }
    return elapsed;
}

static double run_feature_3(const PascalTriangle *pt, u64 target_l, bool show_stats) {
    double start = get_time_ns();
    u64 count = 0;
    for (int i = 0; i < pt->n; i++) {
        for (int j = 0; j <= i; j++) {
            if (pt->rows[i][j] == target_l) {
                count++;
            }
        }
    }
    double elapsed = get_time_ns() - start;

    printf("\n[3] Số lần xuất hiện của số %llu trong tam giác = %llu\n",
           (unsigned long long)target_l, (unsigned long long)count);
    if (show_stats) {
        print_complexity_and_time("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed);
    }
    return elapsed;
}

static int binary_search_u64(const u64 *arr, int len, u64 target) {
    int lo = 0;
    int hi = len - 1;
    while (lo <= hi) {
        int mid = lo + (hi - lo) / 2;
        if (arr[mid] == target) {
            return mid;
        }
        if (arr[mid] < target) {
            lo = mid + 1;
        } else {
            hi = mid - 1;
        }
    }
    return -1;
}

static double run_feature_4(const PascalTriangle *pt, bool show_stats) {
    double start = get_time_ns();

    u64 fibs[100];
    bool found[100];
    int fib_count = 0;

    u64 a = 1, b = 2;
    if (pt->max_val >= 1) {
        fibs[fib_count] = 1;
        found[fib_count] = false;
        fib_count++;
    }
    while (b <= pt->max_val && fib_count < 100) {
        fibs[fib_count] = b;
        found[fib_count] = false;
        fib_count++;
        if (a > ULLONG_MAX - b) {
            break;
        }
        u64 next = a + b;
        a = b;
        b = next;
    }

    for (int i = 0; i < pt->n; i++) {
        for (int j = 0; j <= i / 2; j++) {
            int idx = binary_search_u64(fibs, fib_count, pt->rows[i][j]);
            if (idx >= 0) {
                found[idx] = true;
            }
        }
    }

    double elapsed = get_time_ns() - start;

    printf("\n[4] Dãy số Fibonacci đang có trong tam giác Pascal:\n    ");
    bool first = true;
    int total_found = 0;
    for (int i = 0; i < fib_count; i++) {
        if (found[i]) {
            if (!first) {
                printf(", ");
            }
            printf("%llu", (unsigned long long)fibs[i]);
            first = false;
            total_found++;
        }
    }
    printf("  (Tổng cộng: %d số)\n", total_found);
    if (show_stats) {
        print_complexity_and_time("O(n^2 * log(n))", "O(n) phụ trợ (O(n^2) lưu tam giác)", elapsed);
    }
    return elapsed;
}

static double run_feature_5(const PascalTriangle *pt, bool show_stats) {
    double start = get_time_ns();
    u64 total = 0;
    for (int i = 0; i < pt->n; i++) {
        for (int j = 0; j <= i; j++) {
            total += pt->rows[i][j];
        }
    }
    double elapsed = get_time_ns() - start;

    printf("\n[5] Tổng tất cả các phần tử trong tam giác Pascal = %llu\n", (unsigned long long)total);
    if (show_stats) {
        print_complexity_and_time("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsed);
    }
    return elapsed;
}

static int cmp_u64(const void *a, const void *b) {
    u64 va = *(const u64 *)a;
    u64 vb = *(const u64 *)b;
    if (va < vb) return -1;
    if (va > vb) return 1;
    return 0;
}

static double run_feature_6(const PascalTriangle *pt, bool show_stats) {
    double start = get_time_ns();

    size_t max_items = (size_t)pt->n * (size_t)(pt->n + 1) / 2;
    u64 *vals = (u64 *)malloc(max_items * sizeof(u64));
    size_t cnt = 0;
    if (vals) {
        for (int i = 0; i < pt->n; i++) {
            for (int j = 0; j <= i / 2; j++) {
                vals[cnt++] = pt->rows[i][j];
            }
        }
        qsort(vals, cnt, sizeof(u64), cmp_u64);
    }

    size_t distinct = 0;
    if (cnt > 0) {
        distinct = 1;
        for (size_t i = 1; i < cnt; i++) {
            if (vals[i] != vals[i - 1]) {
                distinct++;
            }
        }
    }
    free(vals);

    double elapsed = get_time_ns() - start;

    printf("\n[6] Số lượng số khác nhau tồn tại trong tam giác = %zu\n", distinct);
    if (show_stats) {
        print_complexity_and_time("O(n^2 * log(n))", "O(n^2) phụ trợ", elapsed);
    }
    return elapsed;
}

static void run_feature_7(const PascalTriangle *pt) {
    int k = 1;
    u64 target_l = 1;
    char prompt_k[128];
    snprintf(prompt_k, sizeof(prompt_k), "Nhập chỉ số hàng k cho chức năng 2 (1..%d): ", pt->n);
    if (!read_int_range(prompt_k, 1, pt->n, &k)) {
        return;
    }
    if (!read_u64_non_neg("Nhập số L cần đếm cho chức năng 3: ", &target_l)) {
        return;
    }

    printf("\n=== THỰC HIỆN TOÀN BỘ TỪ 1 TỚI 6 ===\n");
    double total_ns = 0.0;
    total_ns += run_feature_1(pt, false);
    total_ns += run_feature_2(pt, k, false);
    total_ns += run_feature_3(pt, target_l, false);
    total_ns += run_feature_4(pt, false);
    total_ns += run_feature_5(pt, false);
    total_ns += run_feature_6(pt, false);

    printf("\n[7] TỔNG KẾT TOÀN BỘ (1 -> 6):\n");
    print_complexity_and_time("O(n^2 * log(n))", "O(n^2)", total_ns);
}

int main(void) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif

    printf("==================================================\n");
    printf("       CHƯƠNG TRÌNH TAM GIÁC PASCAL (C)\n");
    printf("==================================================\n");

    while (true) {
        int n = 0;
        if (!read_int_range("\nNhập số hàng (chiều cao, số tầng) tam giác Pascal (1..64, nhập 0 để thoát): ", 0, 64, &n)) {
            break;
        }
        if (n == 0) {
            printf("Tạm biệt!\n");
            break;
        }

        double build_start = get_time_ns();
        PascalTriangle *pt = create_triangle(n);
        double build_elapsed = get_time_ns() - build_start;
        if (!pt) {
            fprintf(stderr, "Không đủ bộ nhớ để khởi tạo tam giác Pascal!\n");
            return 1;
        }
        printf("Đã khởi tạo tam giác Pascal %d tầng (Thời gian tạo: %.4f ms, Độ phức tạp: O(n^2)).\n",
               n, build_elapsed / 1e6);

        bool back = false;
        while (!back) {
            printf("\n--- MENU CHỨC NĂNG (n = %d) ---\n", n);
            printf("1. In ra tam giác Pascal đúng hình tam giác\n");
            printf("2. Tính tổng tại 1 hàng k\n");
            printf("3. Đếm số lần xuất hiện của 1 số L\n");
            printf("4. In ra dãy số Fibonacci đang có trong tam giác\n");
            printf("5. Tính tổng của tam giác này\n");
            printf("6. Số lượng số khác nhau tồn tại trong tam giác\n");
            printf("7. Thực hiện toàn bộ từ 1 tới 6\n");
            printf("0. Quay lại (nhập lại số hàng / thoát)\n");

            int choice = 0;
            if (!read_int_range("Chọn chức năng (0..7): ", 0, 7, &choice)) {
                back = true;
                n = 0;
                break;
            }

            switch (choice) {
                case 1:
                    run_feature_1(pt, true);
                    break;
                case 2: {
                    int k = 1;
                    char prompt_k[128];
                    snprintf(prompt_k, sizeof(prompt_k), "Nhập chỉ số hàng k (1..%d, hàng 1 là đỉnh [1]): ", n);
                    if (read_int_range(prompt_k, 1, n, &k)) {
                        run_feature_2(pt, k, true);
                    }
                    break;
                }
                case 3: {
                    u64 target_l = 0;
                    if (read_u64_non_neg("Nhập số L cần đếm: ", &target_l)) {
                        run_feature_3(pt, target_l, true);
                    }
                    break;
                }
                case 4:
                    run_feature_4(pt, true);
                    break;
                case 5:
                    run_feature_5(pt, true);
                    break;
                case 6:
                    run_feature_6(pt, true);
                    break;
                case 7:
                    run_feature_7(pt);
                    break;
                case 0:
                    back = true;
                    break;
            }
        }

        free_triangle(pt);
        if (n == 0) {
            break;
        }
    }

    return 0;
}
