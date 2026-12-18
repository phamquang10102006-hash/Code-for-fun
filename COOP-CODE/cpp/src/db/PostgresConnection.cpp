#include "db/PostgresConnection.hpp"

#include <stdexcept>
#include <utility>

namespace coop::db {

PgResult::PgResult(PGresult *res) : res_(res) {}

PgResult::~PgResult() {
    if (res_ != nullptr) {
        PQclear(res_);
        res_ = nullptr;
    }
}

PgResult::PgResult(PgResult &&other) noexcept : res_(other.res_) {
    other.res_ = nullptr;
}

PgResult &PgResult::operator=(PgResult &&other) noexcept {
    if (this != &other) {
        if (res_ != nullptr) {
            PQclear(res_);
        }
        res_ = other.res_;
        other.res_ = nullptr;
    }
    return *this;
}

bool PgResult::isOk() const {
    if (res_ == nullptr) {
        return false;
    }
    ExecStatusType st = PQresultStatus(res_);
    return st == PGRES_COMMAND_OK || st == PGRES_TUPLES_OK;
}

ExecStatusType PgResult::status() const {
    return res_ ? PQresultStatus(res_) : PGRES_FATAL_ERROR;
}

std::string PgResult::sqlState() const {
    if (res_ == nullptr) {
        return "";
    }
    const char *state = PQresultErrorField(res_, PG_DIAG_SQLSTATE);
    return state ? std::string(state) : "";
}

std::string PgResult::errorMessage() const {
    if (res_ == nullptr) {
        return "Empty PGresult";
    }
    const char *msg = PQresultErrorMessage(res_);
    return msg ? std::string(msg) : "";
}

int PgResult::rowCount() const {
    return res_ ? PQntuples(res_) : 0;
}

int PgResult::colCount() const {
    return res_ ? PQnfields(res_) : 0;
}

bool PgResult::isNull(int row, int col) const {
    return res_ == nullptr || PQgetisnull(res_, row, col) == 1;
}

std::string PgResult::getString(int row, int col) const {
    if (isNull(row, col)) {
        return "";
    }
    const char *val = PQgetvalue(res_, row, col);
    return val ? std::string(val) : "";
}

int PgResult::getInt(int row, int col) const {
    return std::stoi(getString(row, col));
}

PostgresConnection::PostgresConnection(config::DbConfig config)
    : config_(std::move(config)) {}

PostgresConnection::~PostgresConnection() {
    disconnect();
}

PostgresConnection::PostgresConnection(PostgresConnection &&other) noexcept
    : config_(std::move(other.config_)), conn_(other.conn_) {
    other.conn_ = nullptr;
}

PostgresConnection &PostgresConnection::operator=(PostgresConnection &&other) noexcept {
    if (this != &other) {
        disconnect();
        config_ = std::move(other.config_);
        conn_ = other.conn_;
        other.conn_ = nullptr;
    }
    return *this;
}

void PostgresConnection::connect() {
    disconnect();
    conn_ = PQconnectdb(config_.toConnectionString().c_str());
    if (conn_ == nullptr || PQstatus(conn_) != CONNECTION_OK) {
        std::string err = conn_ ? PQerrorMessage(conn_) : "Cannot allocate PGconn";
        disconnect();
        throw std::runtime_error("Ket noi PostgreSQL that bai: " + err);
    }

    PgResult tzRes = exec("SET TIME ZONE 'UTC';");
    if (!tzRes.isOk()) {
        std::string err = tzRes.errorMessage();
        disconnect();
        throw std::runtime_error("Khong the dong bo mui gio UTC: " + err);
    }
}

void PostgresConnection::disconnect() noexcept {
    if (conn_ != nullptr) {
        PQfinish(conn_);
        conn_ = nullptr;
    }
}

bool PostgresConnection::isConnected() const noexcept {
    return conn_ != nullptr && PQstatus(conn_) == CONNECTION_OK;
}

PgResult PostgresConnection::exec(const std::string &sql) {
    if (!isConnected()) {
        throw std::runtime_error("Chua ket noi toi PostgreSQL.");
    }
    return PgResult(PQexec(conn_, sql.c_str()));
}

PgResult PostgresConnection::execParams(const std::string &sql,
                                        const std::vector<std::optional<std::string>> &params) {
    if (!isConnected()) {
        throw std::runtime_error("Chua ket noi toi PostgreSQL.");
    }

    std::vector<const char *> paramValues;
    paramValues.reserve(params.size());
    for (const auto &p : params) {
        paramValues.push_back(p.has_value() ? p->c_str() : nullptr);
    }

    return PgResult(PQexecParams(
        conn_,
        sql.c_str(),
        static_cast<int>(paramValues.size()),
        nullptr,
        paramValues.empty() ? nullptr : paramValues.data(),
        nullptr,
        nullptr,
        0));
}

} // namespace coop::db
