#include "ui/ConsoleMenu.hpp"

#include <algorithm>
#include <cctype>
#include <iomanip>
#include <iostream>

namespace coop::ui {

ConsoleMenu::ConsoleMenu(repositories::FavoriteRepository &repo) : repo_(repo) {}

std::string ConsoleMenu::trim(const std::string &s) {
    size_t start = 0;
    if (s.size() >= 3 &&
        static_cast<unsigned char>(s[0]) == 0xEF &&
        static_cast<unsigned char>(s[1]) == 0xBB &&
        static_cast<unsigned char>(s[2]) == 0xBF) {
        start = 3;
    }
    while (start < s.size() && std::isspace(static_cast<unsigned char>(s[start]))) {
        ++start;
    }
    size_t end = s.size();
    while (end > start && std::isspace(static_cast<unsigned char>(s[end - 1]))) {
        --end;
    }
    return s.substr(start, end - start);
}

bool ConsoleMenu::readLine(const std::string &prompt, std::string &out) {
    std::cout << prompt << std::flush;
    if (!std::getline(std::cin, out)) {
        return false;
    }
    out = trim(out);
    return true;
}

std::optional<int> ConsoleMenu::readInt(const std::string &prompt) {
    std::string line;
    if (!readLine(prompt, line)) {
        return std::nullopt;
    }
    if (line.empty()) {
        return std::nullopt;
    }
    try {
        size_t pos = 0;
        int val = std::stoi(line, &pos, 10);
        if (pos != line.size()) {
            return std::nullopt;
        }
        return val;
    } catch (...) {
        return std::nullopt;
    }
}

bool ConsoleMenu::confirmAction(const std::string &prompt) {
    std::string input;
    if (!readLine(prompt, input)) {
        return false;
    }
    std::transform(input.begin(), input.end(), input.begin(),
                   [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
    return input == "y" || input == "yes" || input == "c" || input == "co";
}

void ConsoleMenu::printCategoriesTable(const std::vector<models::Category> &categories) const {
    if (categories.empty()) {
        std::cout << "\n[Danh sách chỉ mục đang trống]\n";
        return;
    }
    std::cout << "\n--- DANH SÁCH CHỈ MỤC ---\n";
    std::cout << std::left
              << std::setw(6) << "ID"
              << std::setw(28) << "Tên chỉ mục"
              << std::setw(12) << "Số mục"
              << std::setw(25) << "Cập nhật (UTC)" << "\n";
    std::cout << std::string(71, '-') << "\n";
    for (const auto &cat : categories) {
        std::cout << std::left
                  << std::setw(6) << cat.id
                  << std::setw(28) << cat.name
                  << std::setw(12) << cat.itemCount
                  << std::setw(25) << cat.updatedAtUtc << "\n";
    }
}

void ConsoleMenu::printItemsTable(const std::vector<models::FavoriteItem> &items) const {
    if (items.empty()) {
        std::cout << "\n[Chỉ mục này chưa có thành phần nào]\n";
        return;
    }
    std::cout << "\n--- DANH SÁCH THÀNH PHẦN ---\n";
    std::cout << std::left
              << std::setw(6) << "ID"
              << std::setw(12) << "Loại"
              << std::setw(24) << "Tên thành phần"
              << std::setw(36) << "Chi tiết / Tài khoản"
              << std::setw(25) << "Cập nhật (UTC)" << "\n";
    std::cout << std::string(103, '-') << "\n";
    for (const auto &item : items) {
        std::string typeLabel = (item.itemType == "account") ? "Tài khoản" : "Ghi chú";
        std::string detail;
        if (item.itemType == "account") {
            detail = "TK: " + item.accountUsername.value_or("") +
                     " | MK: " + item.accountPassword.value_or("");
            if (item.note.has_value() && !item.note->empty()) {
                detail += " (" + *item.note + ")";
            }
        } else {
            detail = item.note.has_value() ? *item.note : "(không có)";
        }

        std::cout << std::left
                  << std::setw(6) << item.id
                  << std::setw(12) << typeLabel
                  << std::setw(24) << item.name
                  << std::setw(36) << detail
                  << std::setw(25) << item.updatedAtUtc << "\n";
    }
}

void ConsoleMenu::run() {
    while (true) {
        std::cout << "\n==================================================\n";
        std::cout << "     QUẢN LÝ SỞ THÍCH THEO CHỈ MỤC (C++ / PG)\n";
        std::cout << "==================================================\n";
        std::cout << "1. Thêm chỉ mục mới\n";
        std::cout << "2. Sửa tên chỉ mục\n";
        std::cout << "3. Xem 1 chỉ mục nhất định\n";
        std::cout << "4. Xóa chỉ mục\n";
        std::cout << "0. Thoát\n";

        std::string choice;
        if (!readLine("Chọn chức năng: ", choice)) {
            std::cout << "\nĐã kết thúc phiên làm việc.\n";
            break;
        }

        if (choice == "1") {
            handleAddCategory();
        } else if (choice == "2") {
            handleRenameCategory();
        } else if (choice == "3") {
            handleViewCategoryMenu();
        } else if (choice == "4") {
            handleDeleteCategory();
        } else if (choice == "0") {
            std::cout << "Tạm biệt!\n";
            break;
        } else {
            std::cout << "Lựa chọn không hợp lệ. Vui lòng chọn 0..4.\n";
        }
    }
}

void ConsoleMenu::handleAddCategory() {
    std::string name;
    if (!readLine("Nhập tên chỉ mục mới: ", name)) {
        return;
    }

    auto res = repo_.createCategory(name);
    if (res.ok() && res.value.has_value()) {
        std::cout << "Thành công: Đã tạo chỉ mục #" << res.value->id
                  << " \"" << res.value->name << "\" (UTC: " << res.value->createdAtUtc << ").\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

void ConsoleMenu::handleRenameCategory() {
    auto categories = repo_.listCategories();
    printCategoriesTable(categories);
    if (categories.empty()) {
        return;
    }

    auto idOpt = readInt("Nhập ID chỉ mục cần sửa tên: ");
    if (!idOpt.has_value()) {
        std::cout << "ID không hợp lệ.\n";
        return;
    }

    auto existing = repo_.getCategoryById(*idOpt);
    if (!existing.has_value()) {
        std::cout << "Không tìm thấy chỉ mục có ID = " << *idOpt << ".\n";
        return;
    }

    std::string newName;
    if (!readLine("Nhập tên mới cho chỉ mục \"" + existing->name + "\": ", newName)) {
        return;
    }

    auto res = repo_.renameCategory(*idOpt, newName);
    if (res.ok() && res.value.has_value()) {
        std::cout << "Thành công: Đã đổi tên thành \"" << res.value->name
                  << "\" (Cập nhật UTC: " << res.value->updatedAtUtc << ").\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

void ConsoleMenu::handleViewCategoryMenu() {
    auto categories = repo_.listCategories();
    printCategoriesTable(categories);
    if (categories.empty()) {
        return;
    }

    auto idOpt = readInt("Nhập ID chỉ mục muốn xem: ");
    if (!idOpt.has_value()) {
        std::cout << "ID không hợp lệ.\n";
        return;
    }

    while (true) {
        auto catOpt = repo_.getCategoryById(*idOpt);
        if (!catOpt.has_value()) {
            std::cout << "Chỉ mục ID = " << *idOpt << " không tồn tại.\n";
            return;
        }
        const models::Category &cat = *catOpt;

        std::cout << "\n--------------------------------------------------\n";
        std::cout << "CHỈ MỤC #" << cat.id << ": " << cat.name
                  << " (" << cat.itemCount << " thành phần)\n";
        std::cout << "Tạo lúc: " << cat.createdAtUtc
                  << " | Cập nhật: " << cat.updatedAtUtc << "\n";
        std::cout << "--------------------------------------------------\n";
        std::cout << "3.1. Xem toàn bộ thành phần trong chỉ mục đã chọn\n";
        std::cout << "3.2. Thêm thành phần mới vào chỉ mục\n";
        std::cout << "3.3. Sửa thành phần của chỉ mục\n";
        std::cout << "3.4. Xóa thành phần khỏi chỉ mục\n";
        std::cout << "3.0. Quay lại\n";

        std::string subChoice;
        if (!readLine("Chọn thao tác (3.1..3.4 hoặc 3.0): ", subChoice)) {
            return;
        }

        if (subChoice == "3.1" || subChoice == "1") {
            handleListItems(cat);
        } else if (subChoice == "3.2" || subChoice == "2") {
            handleAddItem(cat);
        } else if (subChoice == "3.3" || subChoice == "3") {
            handleEditItem(cat);
        } else if (subChoice == "3.4" || subChoice == "4") {
            handleDeleteItem(cat);
        } else if (subChoice == "3.0" || subChoice == "0") {
            return;
        } else {
            std::cout << "Lựa chọn không hợp lệ. Vui lòng nhập 3.1, 3.2, 3.3, 3.4 hoặc 3.0.\n";
        }
    }
}

void ConsoleMenu::handleDeleteCategory() {
    auto categories = repo_.listCategories();
    printCategoriesTable(categories);
    if (categories.empty()) {
        return;
    }

    auto idOpt = readInt("Nhập ID chỉ mục cần xóa: ");
    if (!idOpt.has_value()) {
        std::cout << "ID không hợp lệ.\n";
        return;
    }

    auto existing = repo_.getCategoryById(*idOpt);
    if (!existing.has_value()) {
        std::cout << "Không tìm thấy chỉ mục có ID = " << *idOpt << ".\n";
        return;
    }

    std::cout << "Cảnh báo: Xóa chỉ mục #" << existing->id << " \"" << existing->name << "\"";
    if (existing->itemCount > 0) {
        std::cout << " sẽ xóa luôn " << existing->itemCount << " thành phần bên trong!";
    }
    std::cout << "\n";

    if (!confirmAction("Xác nhận xóa? (y/n): ")) {
        std::cout << "Đã hủy thao tác xóa.\n";
        return;
    }

    auto res = repo_.deleteCategory(*idOpt);
    if (res.ok()) {
        std::cout << "Thành công: " << res.message << "\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

void ConsoleMenu::handleListItems(const models::Category &category) {
    auto items = repo_.listItemsByCategory(category.id);
    printItemsTable(items);
}

void ConsoleMenu::handleAddItem(const models::Category &category) {
    std::string typeChoice;
    if (!readLine("Chọn loại thành phần (1 = Ghi chú, 2 = Tài khoản): ", typeChoice)) {
        return;
    }
    if (typeChoice != "1" && typeChoice != "2") {
        std::cout << "Lỗi: Vui lòng chọn 1 (Ghi chú) hoặc 2 (Tài khoản).\n";
        return;
    }
    std::string itemType = (typeChoice == "2") ? "account" : "note";

    std::string name;
    if (!readLine("Nhập tên thành phần mới: ", name)) {
        return;
    }
    if (name.empty()) {
        std::cout << "Lỗi: Tên thành phần không được để trống.\n";
        return;
    }

    std::optional<std::string> username = std::nullopt;
    std::optional<std::string> password = std::nullopt;
    if (itemType == "account") {
        std::string u;
        if (!readLine("Nhập tên đăng nhập (username): ", u)) {
            return;
        }
        if (u.empty()) {
            std::cout << "Lỗi: Tên đăng nhập không được để trống.\n";
            return;
        }
        std::string p;
        if (!readLine("Nhập mật khẩu (password): ", p)) {
            return;
        }
        if (p.empty()) {
            std::cout << "Lỗi: Mật khẩu không được để trống.\n";
            return;
        }
        username = u;
        password = p;
    }

    std::string noteInput;
    if (!readLine("Nhập ghi chú (Enter để bỏ qua): ", noteInput)) {
        return;
    }
    std::optional<std::string> note = noteInput.empty() ? std::nullopt : std::optional<std::string>(noteInput);

    auto res = repo_.createItem(category.id, itemType, name, username, password, note);
    if (res.ok() && res.value.has_value()) {
        std::cout << "Thành công: Đã thêm "
                  << (res.value->itemType == "account" ? "tài khoản" : "ghi chú")
                  << " #" << res.value->id
                  << " \"" << res.value->name << "\" vào chỉ mục \"" << category.name << "\".\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

void ConsoleMenu::handleEditItem(const models::Category &category) {
    auto items = repo_.listItemsByCategory(category.id);
    printItemsTable(items);
    if (items.empty()) {
        return;
    }

    auto itemIdOpt = readInt("Nhập ID thành phần cần sửa: ");
    if (!itemIdOpt.has_value()) {
        std::cout << "ID không hợp lệ.\n";
        return;
    }

    auto existing = repo_.getItemByIdInCategory(*itemIdOpt, category.id);
    if (!existing.has_value()) {
        std::cout << "Không tìm thấy thành phần ID = " << *itemIdOpt
                  << " trong chỉ mục \"" << category.name << "\".\n";
        return;
    }

    std::string currentTypeLabel = (existing->itemType == "account") ? "2 = Tài khoản" : "1 = Ghi chú";
    std::string typeInput;
    if (!readLine("Chọn loại mới [hiện tại: " + currentTypeLabel + " | Enter = giữ nguyên, 1 = Ghi chú, 2 = Tài khoản]: ", typeInput)) {
        return;
    }
    std::string updatedType = existing->itemType;
    if (!typeInput.empty()) {
        if (typeInput == "1") {
            updatedType = "note";
        } else if (typeInput == "2") {
            updatedType = "account";
        } else {
            std::cout << "Lỗi: Loại thành phần không hợp lệ.\n";
            return;
        }
    }

    std::string newName;
    if (!readLine("Nhập tên mới cho thành phần \"" + existing->name + "\": ", newName)) {
        return;
    }
    if (newName.empty()) {
        std::cout << "Lỗi: Tên thành phần không được để trống.\n";
        return;
    }

    std::optional<std::string> updatedUsername = std::nullopt;
    std::optional<std::string> updatedPassword = std::nullopt;
    if (updatedType == "account") {
        std::string curU = existing->accountUsername.value_or("");
        std::string uInput;
        if (!readLine("Nhập tên đăng nhập mới [hiện tại: " + (curU.empty() ? "(trống)" : curU) + " | Enter = giữ nguyên]: ", uInput)) {
            return;
        }
        std::string finalU = uInput.empty() ? curU : uInput;
        if (finalU.empty()) {
            std::cout << "Lỗi: Tên đăng nhập không được để trống.\n";
            return;
        }

        std::string curP = existing->accountPassword.value_or("");
        std::string pInput;
        if (!readLine("Nhập mật khẩu mới [Enter = giữ nguyên mật khẩu hiện tại]: ", pInput)) {
            return;
        }
        std::string finalP = pInput.empty() ? curP : pInput;
        if (finalP.empty()) {
            std::cout << "Lỗi: Mật khẩu không được để trống.\n";
            return;
        }
        updatedUsername = finalU;
        updatedPassword = finalP;
    }

    std::string currentNote = existing->note.has_value() ? *existing->note : "(không có)";
    std::string noteInput;
    if (!readLine("Nhập ghi chú mới [hiện tại: " + currentNote + " | Enter = giữ nguyên, '-' = xóa ghi chú]: ", noteInput)) {
        return;
    }

    std::optional<std::string> updatedNote = existing->note;
    if (noteInput == "-") {
        updatedNote = std::nullopt;
    } else if (!noteInput.empty()) {
        updatedNote = noteInput;
    }

    auto res = repo_.updateItem(
        *itemIdOpt, category.id, updatedType, newName, updatedUsername, updatedPassword, updatedNote);
    if (res.ok() && res.value.has_value()) {
        std::cout << "Thành công: Đã cập nhật thành phần #" << res.value->id
                  << " \"" << res.value->name << "\" (UTC: " << res.value->updatedAtUtc << ").\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

void ConsoleMenu::handleDeleteItem(const models::Category &category) {
    auto items = repo_.listItemsByCategory(category.id);
    printItemsTable(items);
    if (items.empty()) {
        return;
    }

    auto itemIdOpt = readInt("Nhập ID thành phần cần xóa: ");
    if (!itemIdOpt.has_value()) {
        std::cout << "ID không hợp lệ.\n";
        return;
    }

    auto existing = repo_.getItemByIdInCategory(*itemIdOpt, category.id);
    if (!existing.has_value()) {
        std::cout << "Không tìm thấy thành phần ID = " << *itemIdOpt
                  << " trong chỉ mục \"" << category.name << "\".\n";
        return;
    }

    if (!confirmAction("Xác nhận xóa thành phần #" + std::to_string(existing->id) +
                       " \"" + existing->name + "\"? (y/n): ")) {
        std::cout << "Đã hủy thao tác xóa.\n";
        return;
    }

    auto res = repo_.deleteItem(*itemIdOpt, category.id);
    if (res.ok()) {
        std::cout << "Thành công: " << res.message << "\n";
    } else {
        std::cout << "Lỗi: " << res.message << "\n";
    }
}

} // namespace coop::ui
