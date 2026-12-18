#pragma once

#include <optional>
#include <string>
#include <vector>

#include "db/PostgresConnection.hpp"
#include "models/Category.hpp"
#include "models/FavoriteItem.hpp"

namespace coop::repositories {

enum class OpStatus {
    Ok,
    EmptyName,
    InvalidInput,
    DuplicateName,
    NotFound,
    DbError
};

template <typename T>
struct OpResult {
    OpStatus status = OpStatus::DbError;
    std::string message;
    std::optional<T> value;

    bool ok() const noexcept { return status == OpStatus::Ok; }
};

class FavoriteRepository {
public:
    explicit FavoriteRepository(db::PostgresConnection &conn);

    // Categories CRUD
    std::vector<models::Category> listCategories();
    std::optional<models::Category> getCategoryById(int id);
    OpResult<models::Category> createCategory(const std::string &rawName);
    OpResult<models::Category> renameCategory(int id, const std::string &newRawName);
    OpResult<int> deleteCategory(int id);

    // Favorite items CRUD
    std::vector<models::FavoriteItem> listItemsByCategory(int categoryId);
    std::optional<models::FavoriteItem> getItemByIdInCategory(int itemId, int categoryId);
    OpResult<models::FavoriteItem> createItem(int categoryId,
                                              const std::string &itemType,
                                              const std::string &rawName,
                                              const std::optional<std::string> &rawUsername,
                                              const std::optional<std::string> &rawPassword,
                                              const std::optional<std::string> &rawNote);
    OpResult<models::FavoriteItem> updateItem(int itemId,
                                              int categoryId,
                                              const std::string &itemType,
                                              const std::string &rawName,
                                              const std::optional<std::string> &rawUsername,
                                              const std::optional<std::string> &rawPassword,
                                              const std::optional<std::string> &rawNote);
    OpResult<bool> deleteItem(int itemId, int categoryId);

private:
    db::PostgresConnection &conn_;

    static std::string trim(const std::string &s);
    static models::Category mapCategory(const db::PgResult &res, int row);
    static models::FavoriteItem mapFavoriteItem(const db::PgResult &res, int row);
};

} // namespace coop::repositories
