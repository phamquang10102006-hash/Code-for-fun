cmake_minimum_required(VERSION 3.16)
project(coop_favorites_cpp VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT DEFINED PostgreSQL_ROOT AND EXISTS "${CMAKE_CURRENT_BINARY_DIR}/pgsql/include/libpq-fe.h")
    set(PostgreSQL_ROOT "${CMAKE_CURRENT_BINARY_DIR}/pgsql")
endif()

find_package(PostgreSQL REQUIRED)

add_executable(favorites_app
    src/main.cpp
    src/config/DbConfig.cpp
    src/db/PostgresConnection.cpp
    src/repositories/FavoriteRepository.cpp
    src/ui/ConsoleMenu.cpp
)

target_include_directories(favorites_app
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_link_libraries(favorites_app
    PRIVATE
        PostgreSQL::PostgreSQL
)

if(MSVC)
    target_compile_options(favorites_app PRIVATE /W4 /EHsc /utf-8)
    add_compile_definitions(_CRT_SECURE_NO_WARNINGS)
else()
    target_compile_options(favorites_app PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(WIN32)
    set(_pg_bin_dir "")
    if(DEFINED PostgreSQL_ROOT AND EXISTS "${PostgreSQL_ROOT}/bin/libpq.dll")
        set(_pg_bin_dir "${PostgreSQL_ROOT}/bin")
    elseif(PostgreSQL_LIBRARY_DIRS)
        get_filename_component(_pg_parent "${PostgreSQL_LIBRARY_DIRS}" DIRECTORY)
        if(EXISTS "${_pg_parent}/bin/libpq.dll")
            set(_pg_bin_dir "${_pg_parent}/bin")
        endif()
    endif()

    if(_pg_bin_dir)
        foreach(_dll
            libpq.dll
            libssl-3-x64.dll
            libcrypto-3-x64.dll
            libintl-9.dll
            libiconv-2.dll
            libwinpthread-1.dll
            zlib1.dll
        )
            if(EXISTS "${_pg_bin_dir}/${_dll}")
                add_custom_command(TARGET favorites_app POST_BUILD
                    COMMAND ${CMAKE_COMMAND} -E copy_if_different
                        "${_pg_bin_dir}/${_dll}"
                        "$<TARGET_FILE_DIR:favorites_app>/${_dll}"
                )
            endif()
        endforeach()
    endif()
endif()
