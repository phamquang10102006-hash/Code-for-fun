#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

using u64 = std::uint64_t;
using Clock = std::chrono::high_resolution_clock;

static void printComplexityAndTime(const std::string &timeComp,
                                   const std::string &spaceComp,
                                   double elapsedNs) {
    double elapsedMs = elapsedNs / 1e6;
    double elapsedUs = elapsedNs / 1e3;
    std::cout << "--------------------------------------------------\n";
    std::cout << "Độ phức tạp thời gian : " << timeComp << "\n";
    std::cout << "Độ phức tạp không gian: " << spaceComp << "\n";
    std::cout << std::fixed << std::setprecision(4)
              << "Thời gian chạy        : " << elapsedMs << " ms ("
              << std::setprecision(2) << elapsedUs << " us)\n";
    std::cout << "--------------------------------------------------\n";
}

static std::string trim(const std::string &s) {
    size_t offset = 0;
    if (s.size() >= 3 &&
        static_cast<unsigned char>(s[0]) == 0xEF &&
        static_cast<unsigned char>(s[1]) == 0xBB &&
        static_cast<unsigned char>(s[2]) == 0xBF) {
        offset = 3;
    }
    size_t start = s.find_first_not_of(" \t\r\n", offset);
    if (start == std::string::npos) {
        return "";
    }
    size_t end = s.find_last_not_of(" \t\r\n");
    return s.substr(start, end - start + 1);
}

static bool readIntRange(const std::string &prompt, int minVal, int maxVal, int &outVal) {
    std::string line;
    while (true) {
        std::cout << prompt << std::flush;
        if (!std::getline(std::cin, line)) {
            return false;
        }
        std::string s = trim(line);
        if (s.empty()) {
            std::cout << "Vui lòng nhập một số nguyên hợp lệ!\n";
            continue;
        }
        try {
            size_t pos = 0;
            long long val = std::stoll(s, &pos, 10);
            if (pos != s.size() || val < minVal || val > maxVal) {
                std::cout << "Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng ["
                          << minVal << ", " << maxVal << "].\n";
                continue;
            }
            outVal = static_cast<int>(val);
            return true;
        } catch (...) {
            std::cout << "Giá trị không hợp lệ! Vui lòng nhập số nguyên trong khoảng ["
                      << minVal << ", " << maxVal << "].\n";
        }
    }
}

static bool readU64NonNeg(const std::string &prompt, u64 &outVal) {
    std::string line;
    while (true) {
        std::cout << prompt << std::flush;
        if (!std::getline(std::cin, line)) {
            return false;
        }
        std::string s = trim(line);
        if (s.empty() || s[0] == '-') {
            std::cout << "Vui lòng nhập một số nguyên không âm hợp lệ!\n";
            continue;
        }
        try {
            size_t pos = 0;
            unsigned long long val = std::stoull(s, &pos, 10);
            if (pos != s.size()) {
                std::cout << "Vui lòng nhập một số nguyên không âm hợp lệ!\n";
                continue;
            }
            outVal = static_cast<u64>(val);
            return true;
        } catch (...) {
            std::cout << "Giá trị vượt quá phạm vi hoặc không hợp lệ! Vui lòng thử lại.\n";
        }
    }
}

class PascalTriangle {
public:
    explicit PascalTriangle(int n) : n_(n), maxVal_(1) {
        rows_.resize(n_);
        for (int i = 0; i < n_; ++i) {
            rows_[i].assign(i + 1, 1);
            for (int j = 1; j < i; ++j) {
                rows_[i][j] = rows_[i - 1][j - 1] + rows_[i - 1][j];
                if (rows_[i][j] > maxVal_) {
                    maxVal_ = rows_[i][j];
                }
            }
        }
    }

    int height() const { return n_; }

    double feature1Print(bool showStats = true) const {
        std::cout << "\n[1] TAM GIÁC PASCAL (" << n_ << " hàng):\n\n";
        auto start = Clock::now();

        int maxDigits = static_cast<int>(std::to_string(maxVal_).size());
        int slot = ((maxDigits + 1) % 2 == 0) ? (maxDigits + 1) : (maxDigits + 2);
        int step = slot / 2;

        std::string out;
        out.reserve(static_cast<size_t>(n_) * static_cast<size_t>(n_) * static_cast<size_t>(slot));
        for (int i = 0; i < n_; ++i) {
            out.append(static_cast<size_t>((n_ - 1 - i) * step), ' ');
            for (int j = 0; j <= i; ++j) {
                std::string numStr = std::to_string(rows_[i][j]);
                int len = static_cast<int>(numStr.size());
                int leftPad = (slot - len) / 2;
                int rightPad = slot - len - leftPad;
                out.append(static_cast<size_t>(leftPad), ' ');
                out.append(numStr);
                out.append(static_cast<size_t>(rightPad), ' ');
            }
            out.push_back('\n');
        }
        std::cout << out;

        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();
        if (showStats) {
            std::cout << "\n";
            printComplexityAndTime("O(n^2)", "O(n^2) (lưu tam giác), O(n^2) đệm chuỗi in", elapsedNs);
        }
        return elapsedNs;
    }

    double feature2RowSum(int k, bool showStats = true) const {
        auto start = Clock::now();
        u64 sum = 0;
        for (u64 val : rows_[k - 1]) {
            sum += val;
        }
        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();

        std::cout << "\n[2] Tổng các phần tử tại hàng " << k << " (hàng 1 là đỉnh [1]) = " << sum << "\n";
        if (showStats) {
            printComplexityAndTime("O(k) (tối đa O(n))", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    double feature3CountValue(u64 targetL, bool showStats = true) const {
        auto start = Clock::now();
        u64 count = 0;
        for (int i = 0; i < n_; ++i) {
            for (int j = 0; j <= i; ++j) {
                if (rows_[i][j] == targetL) {
                    ++count;
                }
            }
        }
        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();

        std::cout << "\n[3] Số lần xuất hiện của số " << targetL << " trong tam giác = " << count << "\n";
        if (showStats) {
            printComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    double feature4Fibonacci(bool showStats = true) const {
        auto start = Clock::now();

        std::vector<u64> fibs;
        if (maxVal_ >= 1) {
            fibs.push_back(1);
        }
        u64 a = 1, b = 2;
        while (b <= maxVal_) {
            fibs.push_back(b);
            if (a > (std::numeric_limits<u64>::max)() - b) {
                break;
            }
            u64 next = a + b;
            a = b;
            b = next;
        }

        std::vector<bool> found(fibs.size(), false);
        for (int i = 0; i < n_; ++i) {
            for (int j = 0; j <= i / 2; ++j) {
                auto it = std::lower_bound(fibs.begin(), fibs.end(), rows_[i][j]);
                if (it != fibs.end() && *it == rows_[i][j]) {
                    found[static_cast<size_t>(it - fibs.begin())] = true;
                }
            }
        }

        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();

        std::cout << "\n[4] Dãy số Fibonacci đang có trong tam giác Pascal:\n    ";
        bool first = true;
        int totalFound = 0;
        for (size_t i = 0; i < fibs.size(); ++i) {
            if (found[i]) {
                if (!first) {
                    std::cout << ", ";
                }
                std::cout << fibs[i];
                first = false;
                ++totalFound;
            }
        }
        std::cout << "  (Tổng cộng: " << totalFound << " số)\n";
        if (showStats) {
            printComplexityAndTime("O(n^2 * log(n))", "O(n) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    double feature5TotalSum(bool showStats = true) const {
        auto start = Clock::now();
        u64 total = 0;
        for (int i = 0; i < n_; ++i) {
            for (int j = 0; j <= i; ++j) {
                total += rows_[i][j];
            }
        }
        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();

        std::cout << "\n[5] Tổng tất cả các phần tử trong tam giác Pascal = " << total << "\n";
        if (showStats) {
            printComplexityAndTime("O(n^2)", "O(1) phụ trợ (O(n^2) lưu tam giác)", elapsedNs);
        }
        return elapsedNs;
    }

    double feature6DistinctCount(bool showStats = true) const {
        auto start = Clock::now();
        std::unordered_set<u64> uniqueVals;
        uniqueVals.reserve(static_cast<size_t>(n_) * static_cast<size_t>(n_) / 4 + 4);
        for (int i = 0; i < n_; ++i) {
            for (int j = 0; j <= i / 2; ++j) {
                uniqueVals.insert(rows_[i][j]);
            }
        }
        size_t distinct = uniqueVals.size();
        auto end = Clock::now();
        double elapsedNs = std::chrono::duration<double, std::nano>(end - start).count();

        std::cout << "\n[6] Số lượng số khác nhau tồn tại trong tam giác = " << distinct << "\n";
        if (showStats) {
            printComplexityAndTime("O(n^2) trung bình", "O(n^2) phụ trợ", elapsedNs);
        }
        return elapsedNs;
    }

    void feature7RunAll() const {
        int k = 1;
        u64 targetL = 1;
        if (!readIntRange("Nhập chỉ số hàng k cho chức năng 2 (1.." + std::to_string(n_) + "): ", 1, n_, k)) {
            return;
        }
        if (!readU64NonNeg("Nhập số L cần đếm cho chức năng 3: ", targetL)) {
            return;
        }

        std::cout << "\n=== THỰC HIỆN TOÀN BỘ TỪ 1 TỚI 6 ===\n";
        double totalNs = 0.0;
        totalNs += feature1Print(false);
        totalNs += feature2RowSum(k, false);
        totalNs += feature3CountValue(targetL, false);
        totalNs += feature4Fibonacci(false);
        totalNs += feature5TotalSum(false);
        totalNs += feature6DistinctCount(false);

        std::cout << "\n[7] TỔNG KẾT TOÀN BỘ (1 -> 6):\n";
        printComplexityAndTime("O(n^2 * log(n))", "O(n^2)", totalNs);
    }

private:
    int n_;
    u64 maxVal_;
    std::vector<std::vector<u64>> rows_;
};

int main() {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif

    std::cout << "==================================================\n";
    std::cout << "      CHƯƠNG TRÌNH TAM GIÁC PASCAL (C++)\n";
    std::cout << "==================================================\n";

    while (true) {
        int n = 0;
        if (!readIntRange("\nNhập số hàng (chiều cao, số tầng) tam giác Pascal (1..64, nhập 0 để thoát): ", 0, 64, n)) {
            break;
        }
        if (n == 0) {
            std::cout << "Tạm biệt!\n";
            break;
        }

        auto buildStart = Clock::now();
        PascalTriangle pt(n);
        auto buildEnd = Clock::now();
        double buildMs = std::chrono::duration<double, std::milli>(buildEnd - buildStart).count();
        std::cout << std::fixed << std::setprecision(4)
                  << "Đã khởi tạo tam giác Pascal " << n << " tầng (Thời gian tạo: "
                  << buildMs << " ms, Độ phức tạp: O(n^2)).\n";

        bool back = false;
        while (!back) {
            std::cout << "\n--- MENU CHỨC NĂNG (n = " << n << ") ---\n";
            std::cout << "1. In ra tam giác Pascal đúng hình tam giác\n";
            std::cout << "2. Tính tổng tại 1 hàng k\n";
            std::cout << "3. Đếm số lần xuất hiện của 1 số L\n";
            std::cout << "4. In ra dãy số Fibonacci đang có trong tam giác\n";
            std::cout << "5. Tính tổng của tam giác này\n";
            std::cout << "6. Số lượng số khác nhau tồn tại trong tam giác\n";
            std::cout << "7. Thực hiện toàn bộ từ 1 tới 6\n";
            std::cout << "0. Quay lại (nhập lại số hàng / thoát)\n";

            int choice = 0;
            if (!readIntRange("Chọn chức năng (0..7): ", 0, 7, choice)) {
                back = true;
                n = 0;
                break;
            }

            switch (choice) {
                case 1:
                    pt.feature1Print();
                    break;
                case 2: {
                    int k = 1;
                    if (readIntRange("Nhập chỉ số hàng k (1.." + std::to_string(n) + ", hàng 1 là đỉnh [1]): ", 1, n, k)) {
                        pt.feature2RowSum(k);
                    }
                    break;
                }
                case 3: {
                    u64 targetL = 0;
                    if (readU64NonNeg("Nhập số L cần đếm: ", targetL)) {
                        pt.feature3CountValue(targetL);
                    }
                    break;
                }
                case 4:
                    pt.feature4Fibonacci();
                    break;
                case 5:
                    pt.feature5TotalSum();
                    break;
                case 6:
                    pt.feature6DistinctCount();
                    break;
                case 7:
                    pt.feature7RunAll();
                    break;
                case 0:
                    back = true;
                    break;
            }
        }

        if (n == 0) {
            break;
        }
    }

    return 0;
}
