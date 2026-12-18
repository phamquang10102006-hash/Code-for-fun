#pragma once

#include <optional>
#include <string>

namespace coop::models {

struct FavoriteItem {
    int id = 0;
    int categoryId = 0;
    std::string itemType = "note"; // "note" (1 = ghi chú) hoặc "account" (2 = tài khoản)
    std::string name;
    std::optional<std::string> accountUsername;
    std::optional<std::string> accountPassword;
    std::optional<std::string> note;
    std::string createdAtUtc;
    std::string updatedAtUtc;
};

} // namespace coop::models
