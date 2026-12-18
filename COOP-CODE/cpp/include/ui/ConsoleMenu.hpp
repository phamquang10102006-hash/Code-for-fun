#pragma once

#include <optional>
#include <string>
#include <vector>

#include "repositories/FavoriteRepository.hpp"

namespace coop::ui {

class ConsoleMenu {
public:
    explicit ConsoleMenu(repositories::FavoriteRepository &repo);
    void run();

private:
    repositories::FavoriteRepository &repo_;

    // Các luồng chính: 1, 2, 3, 4
    void handleAddCategory();
    void handleRenameCategory();
    void handleViewCategoryMenu();
    void handleDeleteCategory();

    // Luồng con của mục 3: 3.1, 3.2, 3.3, 3.4
    void handleListItems(const models::Category &category);
    void handleAddItem(const models::Category &category);
    void handleEditItem(const models::Category &category);
    void handleDeleteItem(const models::Category &category);

    // Hiển thị bảng dữ liệu
    void printCategoriesTable(const std::vector<models::Category> &categories) const;
    void printItemsTable(const std::vector<models::FavoriteItem> &items) const;

    // Tiện ích nhập xuất CLI an toàn
    static std::string trim(const std::string &s);
    static bool readLine(const std::string &prompt, std::string &out);
    static std::optional<int> readInt(const std::string &prompt);
    static bool confirmAction(const std::string &prompt);
};

} // namespace coop::ui
