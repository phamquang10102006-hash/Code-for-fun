#pragma once

#include <string>

namespace coop::models {

struct Category {
    int id = 0;
    std::string name;
    std::string createdAtUtc;
    std::string updatedAtUtc;
    int itemCount = 0;
};

} // namespace coop::models
