#include "config/DbConfig.hpp"

#include <cctype>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <unordered_map>
#include <vector>

namespace coop::config {

namespace {

std::string trim(const std::string &s) {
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

std::string stripMatchingQuotes(const std::string &s) {
    if (s.size() >= 2 &&
        ((s.front() == '"' && s.back() == '"') ||
         (s.front() == '\'' && s.back() == '\''))) {
        return s.substr(1, s.size() - 2);
    }
    return s;
}

std::string escapeConnValue(const std::string &value) {
    std::string out = "'";
    for (char ch : value) {
        if (ch == '\\' || ch == '\'') {
            out.push_back('\\');
        }
        out.push_back(ch);
    }
    out.push_back('\'');
    return out;
}

std::unordered_map<std::string, std::string> parseEnvFile(const std::filesystem::path &path) {
    std::unordered_map<std::string, std::string> values;
    std::ifstream ifs(path);
    if (!ifs.is_open()) {
        return values;
    }

    std::string line;
    while (std::getline(ifs, line)) {
        std::string cleaned = trim(line);
        if (cleaned.empty() || cleaned[0] == '#') {
            continue;
        }
        if (cleaned.rfind("export ", 0) == 0) {
            cleaned = trim(cleaned.substr(7));
        }
        size_t eqPos = cleaned.find('=');
        if (eqPos == std::string::npos) {
            continue;
        }
        std::string key = trim(cleaned.substr(0, eqPos));
        std::string val = stripMatchingQuotes(trim(cleaned.substr(eqPos + 1)));
        if (!key.empty()) {
            values[key] = val;
        }
    }
    return values;
}

std::filesystem::path resolveEnvPath(const std::string &explicitEnvPath) {
    if (!explicitEnvPath.empty()) {
        return std::filesystem::path(explicitEnvPath);
    }
    const std::vector<std::filesystem::path> candidates = {
        ".env",
        "../.env",
        "../../.env",
        "../../../.env",
        "../../../../.env",
    };
    for (const auto &p : candidates) {
        std::error_code ec;
        if (std::filesystem::is_regular_file(p, ec)) {
            return p;
        }
    }
    return {};
}

std::string getEnvVar(const char *key) {
#ifdef _WIN32
    char *buf = nullptr;
    size_t len = 0;
    if (_dupenv_s(&buf, &len, key) == 0 && buf != nullptr) {
        std::string val(buf);
        std::free(buf);
        return val;
    }
    if (buf != nullptr) {
        std::free(buf);
    }
    return "";
#else
    if (const char *sysVal = std::getenv(key); sysVal != nullptr) {
        return sysVal;
    }
    return "";
#endif
}

std::string getSetting(const std::unordered_map<std::string, std::string> &envMap,
                       const char *key,
                       const std::string &fallback) {
    std::string sysVal = getEnvVar(key);
    if (!sysVal.empty()) {
        return sysVal;
    }
    auto it = envMap.find(key);
    if (it != envMap.end() && !it->second.empty()) {
        return it->second;
    }
    return fallback;
}

} // namespace

std::string DbConfig::toConnectionString() const {
    return "host=" + escapeConnValue(host) +
           " port=" + std::to_string(port) +
           " dbname=" + escapeConnValue(database) +
           " user=" + escapeConnValue(user) +
           " password=" + escapeConnValue(password) +
           " connect_timeout=5";
}

DbConfig loadDbConfig(const std::string &explicitEnvPath) {
    std::unordered_map<std::string, std::string> envMap;
    std::filesystem::path envPath = resolveEnvPath(explicitEnvPath);
    if (!envPath.empty()) {
        envMap = parseEnvFile(envPath);
    }

    DbConfig cfg;
    cfg.host = getSetting(envMap, "POSTGRES_HOST", "localhost");
    cfg.database = getSetting(envMap, "POSTGRES_DB", "favorites_db");
    cfg.user = getSetting(envMap, "POSTGRES_USER", "favorites_user");
    cfg.password = getSetting(envMap, "POSTGRES_PASSWORD", "");
    cfg.timezone = getSetting(envMap, "PGTZ", "UTC");

    std::string portStr = getSetting(envMap, "POSTGRES_PORT", "5432");
    try {
        int parsedPort = std::stoi(portStr);
        if (parsedPort <= 0 || parsedPort > 65535) {
            throw std::out_of_range("port out of range");
        }
        cfg.port = parsedPort;
    } catch (const std::exception &) {
        throw std::runtime_error("POSTGRES_PORT khong hop le: " + portStr);
    }

    if (cfg.password.empty()) {
        throw std::runtime_error(
            "Thieu POSTGRES_PASSWORD trong .env hoac bien moi truong he thong.");
    }

    return cfg;
}

} // namespace coop::config
