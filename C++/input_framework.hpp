#ifndef INPUT_FRAMEWORK_HPP
#define INPUT_FRAMEWORK_HPP

#include <iomanip>
#include <iostream>
#include <limits>
#include <list>
#include <queue>
#include <sstream>
#include <string>
#include <type_traits>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

namespace input_fw {

inline void setupUtf8() {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif
}

inline std::string trimBomAndSpaces(const std::string &s) {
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

template <typename T>
inline bool parseToken(const std::string &tok, T &out) {
    if constexpr (std::is_same_v<T, std::string>) {
        out = tok;
        return true;
    } else {
        std::istringstream iss(tok);
        iss >> out;
        return !iss.fail() && iss.eof();
    }
}

inline bool readIntRange(const std::string &prompt, int minVal, int maxVal, int &outVal) {
    std::string line;
    while (true) {
        if (!prompt.empty()) {
            std::cout << prompt << std::flush;
        }
        if (!std::getline(std::cin, line)) {
            return false;
        }
        std::string s = trimBomAndSpaces(line);
        long long val = 0;
        if (s.empty() || !parseToken(s, val) || val < minVal || val > maxVal) {
            std::cout << "Giá trị không hợp lệ! Vui lòng nhập số nguyên trong ["
                      << minVal << ", " << maxVal << "].\n";
            continue;
        }
        outVal = static_cast<int>(val);
        return true;
    }
}

template <typename T>
inline bool readNTokens(const std::string &prompt, int count, std::vector<T> &out) {
    out.clear();
    if (count == 0) {
        return true;
    }
    out.reserve(static_cast<size_t>(count));
    if (!prompt.empty()) {
        std::cout << prompt << std::flush;
    }

    std::string line;
    while (static_cast<int>(out.size()) < count) {
        if (!std::getline(std::cin, line)) {
            return false;
        }
        std::string cleaned = trimBomAndSpaces(line);
        std::istringstream iss(cleaned);
        std::string tok;
        bool bad = false;
        while (static_cast<int>(out.size()) < count && (iss >> tok)) {
            T val{};
            if (!parseToken(tok, val)) {
                std::cout << "Token '" << tok << "' không hợp lệ! Vui lòng nhập lại "
                          << (count - static_cast<int>(out.size())) << " phần tử còn lại:\n";
                bad = true;
                break;
            }
            out.push_back(std::move(val));
        }
        if (bad) {
            continue;
        }
    }
    return true;
}

template <typename T>
inline bool readLineTokens(const std::string &prompt, std::vector<T> &out) {
    std::string line;
    while (true) {
        if (!prompt.empty()) {
            std::cout << prompt << std::flush;
        }
        if (!std::getline(std::cin, line)) {
            return false;
        }
        std::string cleaned = trimBomAndSpaces(line);
        out.clear();
        std::istringstream iss(cleaned);
        std::string tok;
        bool ok = true;
        while (iss >> tok) {
            T val{};
            if (!parseToken(tok, val)) {
                std::cout << "Token '" << tok << "' không hợp lệ! Vui lòng nhập lại cả dòng.\n";
                ok = false;
                break;
            }
            out.push_back(std::move(val));
        }
        if (ok) {
            return true;
        }
    }
}

/* ==================== 1. MẢNG 1 CHIỀU ==================== */
template <typename T = long long>
inline std::vector<T> readArray1D() {
    int n = 0;
    if (!readIntRange("Nhập số phần tử mảng 1 chiều (n >= 0): ", 0, 1000000, n) || n == 0) {
        return {};
    }
    std::vector<T> arr;
    readNTokens("Nhập " + std::to_string(n) + " phần tử (cách nhau bởi dấu cách hoặc xuống dòng): ", n, arr);
    return arr;
}

template <typename T>
inline void printArray1D(const std::vector<T> &arr) {
    if (arr.empty()) {
        std::cout << "[] (Mảng rỗng)\n";
        return;
    }
    std::cout << "[";
    for (size_t i = 0; i < arr.size(); ++i) {
        if (i > 0) {
            std::cout << ", ";
        }
        std::cout << arr[i];
    }
    std::cout << "] (size = " << arr.size() << ")\n";
}

/* ==================== 2. MẢNG 2 CHIỀU ==================== */
template <typename T = long long>
inline std::vector<std::vector<T>> readArray2D() {
    int r = 0, c = 0;
    if (!readIntRange("Nhập số hàng (rows >= 1): ", 1, 10000, r)) {
        return {};
    }
    if (!readIntRange("Nhập số cột (cols >= 1): ", 1, 10000, c)) {
        return {};
    }
    std::vector<std::vector<T>> mat(static_cast<size_t>(r));
    for (int i = 0; i < r; ++i) {
        if (!readNTokens("Nhập hàng " + std::to_string(i + 1) + " (" + std::to_string(c) + " phần tử): ", c, mat[static_cast<size_t>(i)])) {
            return {};
        }
    }
    return mat;
}

template <typename T>
inline void printArray2D(const std::vector<std::vector<T>> &mat) {
    if (mat.empty() || mat[0].empty()) {
        std::cout << "[] (Mảng 2 chiều rỗng)\n";
        return;
    }
    std::cout << "Mảng 2 chiều (" << mat.size() << " x " << mat[0].size() << "):\n";
    for (const auto &row : mat) {
        std::cout << "  ";
        for (const auto &val : row) {
            std::cout << std::setw(6) << val << " ";
        }
        std::cout << "\n";
    }
}

/* ==================== 3. LIST (std::list) ==================== */
template <typename T = long long>
inline std::list<T> readList() {
    std::vector<T> tokens;
    readLineTokens("Nhập các phần tử của List (cách nhau bởi dấu cách, Enter trống = rỗng): ", tokens);
    return std::list<T>(tokens.begin(), tokens.end());
}

template <typename T = long long>
inline std::list<T> readListN() {
    int n = 0;
    if (!readIntRange("Nhập số phần tử của List (n >= 0): ", 0, 1000000, n) || n == 0) {
        return {};
    }
    std::vector<T> tokens;
    readNTokens("Nhập " + std::to_string(n) + " phần tử cho List: ", n, tokens);
    return std::list<T>(tokens.begin(), tokens.end());
}

template <typename T>
inline void printList(const std::list<T> &lst) {
    if (lst.empty()) {
        std::cout << "List: [] (rỗng)\n";
        return;
    }
    std::cout << "List (size = " << lst.size() << "): ";
    bool first = true;
    for (const auto &val : lst) {
        if (!first) {
            std::cout << " -> ";
        }
        std::cout << val;
        first = false;
    }
    std::cout << " -> NULL\n";
}

/* ==================== 4. HÀNG ĐỢI (std::queue) ==================== */
template <typename T = long long>
inline std::queue<T> readQueue() {
    std::vector<T> tokens;
    readLineTokens("Nhập các phần tử Hàng đợi từ đầu đến cuối (cách nhau bởi dấu cách, Enter trống = rỗng): ", tokens);
    std::queue<T> q;
    for (auto &v : tokens) {
        q.push(std::move(v));
    }
    return q;
}

template <typename T = long long>
inline std::queue<T> readQueueN() {
    int n = 0;
    if (!readIntRange("Nhập số phần tử Hàng đợi (n >= 0): ", 0, 1000000, n) || n == 0) {
        return {};
    }
    std::vector<T> tokens;
    readNTokens("Nhập " + std::to_string(n) + " phần tử cho Hàng đợi: ", n, tokens);
    std::queue<T> q;
    for (auto &v : tokens) {
        q.push(std::move(v));
    }
    return q;
}

template <typename T>
inline void printQueue(std::queue<T> q) {
    if (q.empty()) {
        std::cout << "Queue: [] (rỗng)\n";
        return;
    }
    std::cout << "Queue (size = " << q.size() << ", front -> rear): [";
    bool first = true;
    while (!q.empty()) {
        if (!first) {
            std::cout << " | ";
        }
        std::cout << q.front();
        q.pop();
        first = false;
    }
    std::cout << "]\n";
}

} // namespace input_fw

#endif // INPUT_FRAMEWORK_HPP
