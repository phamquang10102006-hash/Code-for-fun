#pragma once

#include <libpq-fe.h>

#include <optional>
#include <string>
#include <vector>

#include "config/DbConfig.hpp"

namespace coop::db {

class PgResult {
public:
    explicit PgResult(PGresult *res = nullptr);
    ~PgResult();

    PgResult(const PgResult &) = delete;
    PgResult &operator=(const PgResult &) = delete;
    PgResult(PgResult &&other) noexcept;
    PgResult &operator=(PgResult &&other) noexcept;

    bool isOk() const;
    ExecStatusType status() const;
    std::string sqlState() const;
    std::string errorMessage() const;

    int rowCount() const;
    int colCount() const;
    bool isNull(int row, int col) const;
    std::string getString(int row, int col) const;
    int getInt(int row, int col) const;

private:
    PGresult *res_ = nullptr;
};

class PostgresConnection {
public:
    explicit PostgresConnection(config::DbConfig config);
    ~PostgresConnection();

    PostgresConnection(const PostgresConnection &) = delete;
    PostgresConnection &operator=(const PostgresConnection &) = delete;
    PostgresConnection(PostgresConnection &&other) noexcept;
    PostgresConnection &operator=(PostgresConnection &&other) noexcept;

    void connect();
    void disconnect() noexcept;
    bool isConnected() const noexcept;

    PgResult exec(const std::string &sql);
    PgResult execParams(const std::string &sql,
                        const std::vector<std::optional<std::string>> &params);

private:
    config::DbConfig config_;
    PGconn *conn_ = nullptr;
};

} // namespace coop::db
