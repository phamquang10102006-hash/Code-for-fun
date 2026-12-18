#include "repositories/FavoriteRepository.hpp"

#include <cctype>
#include <stdexcept>

namespace coop::repositories {

FavoriteRepository::FavoriteRepository(db::PostgresConnection &conn) : conn_(conn) {}

std::string FavoriteRepository::trim(const std::string &s) {
    size_t start = 0;
    while (start < s.size() && std::isspace(static_cast<unsigned char>(s[start]))) {
        ++start;
    }
    size_t end = s.size();
    while (end > start && std::isspace(static_cast<unsigned char>(s[end - 1]))) {
        --end;
    }
    return s.substr(start, end - start);
}

models::Category FavoriteRepository::mapCategory(const db::PgResult &res, int row) {
    models::Category cat;
    cat.id = res.getInt(row, 0);
    cat.name = res.getString(row, 1);
    cat.createdAtUtc = res.getString(row, 2);
    cat.updatedAtUtc = res.getString(row, 3);
    cat.itemCount = res.colCount() > 4 ? res.getInt(row, 4) : 0;
    return cat;
}

models::FavoriteItem FavoriteRepository::mapFavoriteItem(const db::PgResult &res, int row) {
    models::FavoriteItem item;
    item.id = res.getInt(row, 0);
    item.categoryId = res.getInt(row, 1);
    item.itemType = res.getString(row, 2);
    item.name = res.getString(row, 3);
    if (!res.isNull(row, 4)) {
        item.accountUsername = res.getString(row, 4);
    }
    if (!res.isNull(row, 5)) {
        item.accountPassword = res.getString(row, 5);
    }
    if (!res.isNull(row, 6)) {
        item.note = res.getString(row, 6);
    }
    item.createdAtUtc = res.getString(row, 7);
    item.updatedAtUtc = res.getString(row, 8);
    return item;
}

std::vector<models::Category> FavoriteRepository::listCategories() {
    const std::string sql =
        "SELECT c.id, c.name, "
        "       TO_CHAR(c.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       TO_CHAR(c.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       COUNT(f.id)::INT "
        "FROM categories c "
        "LEFT JOIN favorite_items f ON f.category_id = c.id "
        "GROUP BY c.id, c.name, c.created_at, c.updated_at "
        "ORDER BY c.id ASC;";

    db::PgResult res = conn_.exec(sql);
    if (!res.isOk()) {
        throw std::runtime_error("Loi truy van danh sach chi muc: " + res.errorMessage());
    }

    std::vector<models::Category> categories;
    categories.reserve(static_cast<size_t>(res.rowCount()));
    for (int i = 0; i < res.rowCount(); ++i) {
        categories.push_back(mapCategory(res, i));
    }
    return categories;
}

std::optional<models::Category> FavoriteRepository::getCategoryById(int id) {
    const std::string sql =
        "SELECT c.id, c.name, "
        "       TO_CHAR(c.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       TO_CHAR(c.updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       COUNT(f.id)::INT "
        "FROM categories c "
        "LEFT JOIN favorite_items f ON f.category_id = c.id "
        "WHERE c.id = $1 "
        "GROUP BY c.id, c.name, c.created_at, c.updated_at;";

    db::PgResult res = conn_.execParams(sql, {std::to_string(id)});
    if (!res.isOk()) {
        throw std::runtime_error("Loi truy van chi muc: " + res.errorMessage());
    }
    if (res.rowCount() == 0) {
        return std::nullopt;
    }
    return mapCategory(res, 0);
}

OpResult<models::Category> FavoriteRepository::createCategory(const std::string &rawName) {
    std::string name = trim(rawName);
    if (name.empty()) {
        return {OpStatus::EmptyName, "Ten chi muc khong duoc de trong.", std::nullopt};
    }

    db::PgResult dup = conn_.execParams(
        "SELECT id FROM categories WHERE LOWER(BTRIM(name)) = LOWER(BTRIM($1));",
        {name});
    if (!dup.isOk()) {
        return {OpStatus::DbError, dup.errorMessage(), std::nullopt};
    }
    if (dup.rowCount() > 0) {
        return {OpStatus::DuplicateName, "Ten chi muc da ton tai (khong phan biet hoa thuong).", std::nullopt};
    }

    const std::string sql =
        "INSERT INTO categories (name) VALUES ($1) "
        "RETURNING id, name, "
        "          TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "          TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "          0;";

    db::PgResult res = conn_.execParams(sql, {name});
    if (!res.isOk()) {
        if (res.sqlState() == "23505") {
            return {OpStatus::DuplicateName, "Ten chi muc da ton tai.", std::nullopt};
        }
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    return {OpStatus::Ok, "Them chi muc thanh cong.", mapCategory(res, 0)};
}

OpResult<models::Category> FavoriteRepository::renameCategory(int id, const std::string &newRawName) {
    std::string newName = trim(newRawName);
    if (newName.empty()) {
        return {OpStatus::EmptyName, "Ten chi muc moi khong duoc de trong.", std::nullopt};
    }

    if (!getCategoryById(id).has_value()) {
        return {OpStatus::NotFound, "Khong tim thay chi muc voi ID da chon.", std::nullopt};
    }

    db::PgResult dup = conn_.execParams(
        "SELECT id FROM categories WHERE LOWER(BTRIM(name)) = LOWER(BTRIM($1)) AND id <> $2;",
        {newName, std::to_string(id)});
    if (!dup.isOk()) {
        return {OpStatus::DbError, dup.errorMessage(), std::nullopt};
    }
    if (dup.rowCount() > 0) {
        return {OpStatus::DuplicateName, "Ten chi muc moi bi trung voi chi muc khac.", std::nullopt};
    }

    const std::string sql =
        "UPDATE categories SET name = $1 WHERE id = $2 "
        "RETURNING id, name, "
        "          TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "          TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"');";

    db::PgResult res = conn_.execParams(sql, {newName, std::to_string(id)});
    if (!res.isOk()) {
        if (res.sqlState() == "23505") {
            return {OpStatus::DuplicateName, "Ten chi muc moi bi trung.", std::nullopt};
        }
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    if (res.rowCount() == 0) {
        return {OpStatus::NotFound, "Khong tim thay chi muc.", std::nullopt};
    }
    return {OpStatus::Ok, "Cap nhat ten chi muc thanh cong.", getCategoryById(id)};
}

OpResult<int> FavoriteRepository::deleteCategory(int id) {
    auto existing = getCategoryById(id);
    if (!existing.has_value()) {
        return {OpStatus::NotFound, "Khong tim thay chi muc voi ID da chon.", std::nullopt};
    }

    db::PgResult res = conn_.execParams("DELETE FROM categories WHERE id = $1;", {std::to_string(id)});
    if (!res.isOk()) {
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    return {OpStatus::Ok, "Da xoa chi muc va cac thanh phan ben trong.", existing->itemCount};
}

std::vector<models::FavoriteItem> FavoriteRepository::listItemsByCategory(int categoryId) {
    const std::string sql =
        "SELECT id, category_id, item_type, name, account_username, account_password, note, "
        "       TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"') "
        "FROM favorite_items "
        "WHERE category_id = $1 "
        "ORDER BY id ASC;";

    db::PgResult res = conn_.execParams(sql, {std::to_string(categoryId)});
    if (!res.isOk()) {
        throw std::runtime_error("Loi truy van thanh phan: " + res.errorMessage());
    }

    std::vector<models::FavoriteItem> items;
    items.reserve(static_cast<size_t>(res.rowCount()));
    for (int i = 0; i < res.rowCount(); ++i) {
        items.push_back(mapFavoriteItem(res, i));
    }
    return items;
}

std::optional<models::FavoriteItem> FavoriteRepository::getItemByIdInCategory(int itemId, int categoryId) {
    const std::string sql =
        "SELECT id, category_id, item_type, name, account_username, account_password, note, "
        "       TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "       TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"') "
        "FROM favorite_items "
        "WHERE id = $1 AND category_id = $2;";

    db::PgResult res = conn_.execParams(sql, {std::to_string(itemId), std::to_string(categoryId)});
    if (!res.isOk()) {
        throw std::runtime_error("Loi truy van thanh phan: " + res.errorMessage());
    }
    if (res.rowCount() == 0) {
        return std::nullopt;
    }
    return mapFavoriteItem(res, 0);
}

OpResult<models::FavoriteItem> FavoriteRepository::createItem(int categoryId,
                                                              const std::string &itemType,
                                                              const std::string &rawName,
                                                              const std::optional<std::string> &rawUsername,
                                                              const std::optional<std::string> &rawPassword,
                                                              const std::optional<std::string> &rawNote) {
    if (itemType != "note" && itemType != "account") {
        return {OpStatus::InvalidInput, "Loai thanh phan chi chap nhan 'note' hoac 'account'.", std::nullopt};
    }

    std::string name = trim(rawName);
    if (name.empty()) {
        return {OpStatus::EmptyName, "Ten thanh phan khong duoc de trong.", std::nullopt};
    }

    std::optional<std::string> username = std::nullopt;
    std::optional<std::string> password = std::nullopt;
    if (itemType == "account") {
        std::string u = rawUsername.has_value() ? trim(*rawUsername) : "";
        std::string p = rawPassword.has_value() ? *rawPassword : "";
        if (u.empty()) {
            return {OpStatus::InvalidInput, "Ten dang nhap khong duoc de trong voi loai tai khoan.", std::nullopt};
        }
        if (p.empty()) {
            return {OpStatus::InvalidInput, "Mat khau khong duoc de trong voi loai tai khoan.", std::nullopt};
        }
        username = u;
        password = p;
    }

    if (!getCategoryById(categoryId).has_value()) {
        return {OpStatus::NotFound, "Chi muc khong ton tai.", std::nullopt};
    }

    db::PgResult dup = conn_.execParams(
        "SELECT id FROM favorite_items WHERE category_id = $1 AND LOWER(BTRIM(name)) = LOWER(BTRIM($2));",
        {std::to_string(categoryId), name});
    if (!dup.isOk()) {
        return {OpStatus::DbError, dup.errorMessage(), std::nullopt};
    }
    if (dup.rowCount() > 0) {
        return {OpStatus::DuplicateName, "Thanh phan nay da ton tai trong chi muc.", std::nullopt};
    }

    std::optional<std::string> note = std::nullopt;
    if (rawNote.has_value()) {
        std::string trimmedNote = trim(*rawNote);
        if (!trimmedNote.empty()) {
            note = trimmedNote;
        }
    }

    const std::string sql =
        "INSERT INTO favorite_items (category_id, item_type, name, account_username, account_password, note) "
        "VALUES ($1, $2, $3, $4, $5, $6) "
        "RETURNING id, category_id, item_type, name, account_username, account_password, note, "
        "          TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "          TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"');";

    db::PgResult res = conn_.execParams(
        sql, {std::to_string(categoryId), itemType, name, username, password, note});
    if (!res.isOk()) {
        if (res.sqlState() == "23505") {
            return {OpStatus::DuplicateName, "Thanh phan bi trung trong chi muc.", std::nullopt};
        }
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    return {OpStatus::Ok, "Them thanh phan thanh cong.", mapFavoriteItem(res, 0)};
}

OpResult<models::FavoriteItem> FavoriteRepository::updateItem(int itemId,
                                                              int categoryId,
                                                              const std::string &itemType,
                                                              const std::string &rawName,
                                                              const std::optional<std::string> &rawUsername,
                                                              const std::optional<std::string> &rawPassword,
                                                              const std::optional<std::string> &rawNote) {
    if (itemType != "note" && itemType != "account") {
        return {OpStatus::InvalidInput, "Loai thanh phan chi chap nhan 'note' hoac 'account'.", std::nullopt};
    }

    std::string name = trim(rawName);
    if (name.empty()) {
        return {OpStatus::EmptyName, "Ten thanh phan khong duoc de trong.", std::nullopt};
    }

    std::optional<std::string> username = std::nullopt;
    std::optional<std::string> password = std::nullopt;
    if (itemType == "account") {
        std::string u = rawUsername.has_value() ? trim(*rawUsername) : "";
        std::string p = rawPassword.has_value() ? *rawPassword : "";
        if (u.empty()) {
            return {OpStatus::InvalidInput, "Ten dang nhap khong duoc de trong voi loai tai khoan.", std::nullopt};
        }
        if (p.empty()) {
            return {OpStatus::InvalidInput, "Mat khau khong duoc de trong voi loai tai khoan.", std::nullopt};
        }
        username = u;
        password = p;
    }

    if (!getItemByIdInCategory(itemId, categoryId).has_value()) {
        return {OpStatus::NotFound, "Khong tim thay thanh phan trong chi muc nay.", std::nullopt};
    }

    db::PgResult dup = conn_.execParams(
        "SELECT id FROM favorite_items WHERE category_id = $1 AND LOWER(BTRIM(name)) = LOWER(BTRIM($2)) AND id <> $3;",
        {std::to_string(categoryId), name, std::to_string(itemId)});
    if (!dup.isOk()) {
        return {OpStatus::DbError, dup.errorMessage(), std::nullopt};
    }
    if (dup.rowCount() > 0) {
        return {OpStatus::DuplicateName, "Ten thanh phan bi trung voi muc khac trong cung chi muc.", std::nullopt};
    }

    std::optional<std::string> note = std::nullopt;
    if (rawNote.has_value()) {
        std::string trimmedNote = trim(*rawNote);
        if (!trimmedNote.empty()) {
            note = trimmedNote;
        }
    }

    const std::string sql =
        "UPDATE favorite_items "
        "SET item_type = $1, name = $2, account_username = $3, account_password = $4, note = $5 "
        "WHERE id = $6 AND category_id = $7 "
        "RETURNING id, category_id, item_type, name, account_username, account_password, note, "
        "          TO_CHAR(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"'), "
        "          TO_CHAR(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS \"UTC\"');";

    db::PgResult res = conn_.execParams(
        sql, {itemType, name, username, password, note, std::to_string(itemId), std::to_string(categoryId)});
    if (!res.isOk()) {
        if (res.sqlState() == "23505") {
            return {OpStatus::DuplicateName, "Ten thanh phan bi trung.", std::nullopt};
        }
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    if (res.rowCount() == 0) {
        return {OpStatus::NotFound, "Khong tim thay thanh phan.", std::nullopt};
    }
    return {OpStatus::Ok, "Cap nhat thanh phan thanh cong.", mapFavoriteItem(res, 0)};
}

OpResult<bool> FavoriteRepository::deleteItem(int itemId, int categoryId) {
    if (!getItemByIdInCategory(itemId, categoryId).has_value()) {
        return {OpStatus::NotFound, "Khong tim thay thanh phan trong chi muc nay.", std::nullopt};
    }

    db::PgResult res = conn_.execParams(
        "DELETE FROM favorite_items WHERE id = $1 AND category_id = $2;",
        {std::to_string(itemId), std::to_string(categoryId)});
    if (!res.isOk()) {
        return {OpStatus::DbError, res.errorMessage(), std::nullopt};
    }
    return {OpStatus::Ok, "Da xoa thanh phan.", true};
}

} // namespace coop::repositories
