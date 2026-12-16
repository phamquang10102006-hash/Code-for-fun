#include "input_framework.hpp"

int main() {
    input_fw::setupUtf8();

    std::cout << "==================================================\n";
    std::cout << "     DEMO KHUNG NHẬP DỮ LIỆU TÁI SỬ DỤNG (C++)\n";
    std::cout << "==================================================\n";

    while (true) {
        std::cout << "\n1. Nhập & in Mảng 1 chiều (std::vector)\n";
        std::cout << "2. Nhập & in Mảng 2 chiều (std::vector<std::vector>)\n";
        std::cout << "3. Nhập & in List (std::list)\n";
        std::cout << "4. Nhập & in Hàng đợi (std::queue)\n";
        std::cout << "0. Thoát\n";

        int choice = 0;
        if (!input_fw::readIntRange("Chọn dạng dữ liệu (0..4): ", 0, 4, choice) || choice == 0) {
            std::cout << "Tạm biệt!\n";
            break;
        }

        if (choice == 1) {
            auto arr = input_fw::readArray1D<long long>();
            std::cout << "Kết quả: ";
            input_fw::printArray1D(arr);
        } else if (choice == 2) {
            auto mat = input_fw::readArray2D<long long>();
            input_fw::printArray2D(mat);
        } else if (choice == 3) {
            auto lst = input_fw::readList<long long>();
            input_fw::printList(lst);
        } else if (choice == 4) {
            auto q = input_fw::readQueue<long long>();
            input_fw::printQueue(q);
        }
    }

    return 0;
}
