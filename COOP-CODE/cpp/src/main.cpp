#include <exception>
#include <iostream>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

#include "config/DbConfig.hpp"
#include "db/PostgresConnection.hpp"
#include "repositories/FavoriteRepository.hpp"
#include "ui/ConsoleMenu.hpp"

int main(int argc, char *argv[]) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
#endif

    try {
        std::string envPath = argc > 1 ? argv[1] : "";
        coop::config::DbConfig cfg = coop::config::loadDbConfig(envPath);

        coop::db::PostgresConnection conn(cfg);
        conn.connect();

        std::cout << "Đã kết nối PostgreSQL (" << cfg.host << ":" << cfg.port
                  << "/" << cfg.database << ", múi giờ: UTC).\n";

        coop::repositories::FavoriteRepository repo(conn);
        coop::ui::ConsoleMenu menu(repo);
        menu.run();
        return 0;
    } catch (const std::exception &ex) {
        std::cerr << "Lỗi khởi động ứng dụng: " << ex.what() << "\n";
        return 1;
    }
}
