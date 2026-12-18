#pragma once

#include <string>

namespace coop::config {

struct DbConfig {
    std::string host = "localhost";
    int port = 5432;
    std::string database = "favorites_db";
    std::string user = "favorites_user";
    std::string password = "";
    std::string timezone = "UTC";

    // Tạo chuỗi kết nối chuẩn libpq, tự động escape ký tự đặc biệt.
    std::string toConnectionString() const;
};

// Đọc cấu hình từ biến môi trường hệ thống hoặc tệp .env dùng chung của dự án.
DbConfig loadDbConfig(const std::string &explicitEnvPath = "");

} // namespace coop::config
