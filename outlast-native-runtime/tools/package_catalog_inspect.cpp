#include "outlast/ue3/package_catalog.hpp"

#include <array>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

namespace {

constexpr std::array<const char*, 7> kStatusNames{
    "packageRoot",
    "resolvedExport",
    "missingPackage",
    "missingExport",
    "invalidOuterChain",
    "unsupportedOuterReference",
    "ambiguousExport"
};

std::size_t status_index(outlast::ue3::ImportResolutionStatus status) {
    return static_cast<std::size_t>(status);
}

std::string json_escape(const std::string& value) {
    std::string result;
    result.reserve(value.size() + 8u);
    for (const unsigned char character : value) {
        switch (character) {
            case '"': result += "\\\""; break;
            case '\\': result += "\\\\"; break;
            case '\n': result += "\\n"; break;
            case '\r': result += "\\r"; break;
            case '\t': result += "\\t"; break;
            default:
                if (character < 0x20u) {
                    result += "?";
                } else {
                    result.push_back(static_cast<char>(character));
                }
                break;
        }
    }
    return result;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "usage: outlast_catalog_inspect <package.upk> <package.upk> [more.upk ...]\n";
        return 2;
    }

    try {
        outlast::ue3::PackageCatalog catalog;
        std::vector<std::string> package_ids;
        package_ids.reserve(static_cast<std::size_t>(argc - 1));

        for (int argument = 1; argument < argc; ++argument) {
            const std::filesystem::path path(argv[argument]);
            auto snapshot = outlast::ue3::load_package_snapshot(path);
            package_ids.push_back(snapshot.package_id);
            catalog.add_package(std::move(snapshot));
        }

        std::array<std::uint64_t, kStatusNames.size()> total_statuses{};
        std::uint64_t total_imports = 0u;

        std::cout << "{\n  \"packageCount\": " << catalog.size() << ",\n"
                  << "  \"packages\": [\n";
        for (std::size_t package_index = 0u;
             package_index < package_ids.size(); ++package_index) {
            const auto resolutions = catalog.resolve_imports(package_ids[package_index]);
            const auto* package = catalog.find_package(package_ids[package_index]);
            if (package == nullptr) {
                throw outlast::ue3::PackageError("Registered package disappeared from the catalog.");
            }

            std::array<std::uint64_t, kStatusNames.size()> statuses{};
            for (const auto& resolution : resolutions) {
                const auto index = status_index(resolution.status);
                if (index >= statuses.size()) {
                    throw outlast::ue3::PackageError("Package catalog returned an unknown import status.");
                }
                ++statuses[index];
                ++total_statuses[index];
            }
            total_imports += resolutions.size();

            std::cout << "    {\n"
                      << "      \"packageId\": \"" << json_escape(package->package_id) << "\",\n"
                      << "      \"importCount\": " << resolutions.size() << ",\n"
                      << "      \"exportCount\": " << package->exports.size() << ",\n"
                      << "      \"resolutionCounts\": {";
            for (std::size_t status = 0u; status < statuses.size(); ++status) {
                std::cout << (status == 0u ? "\n" : ",\n")
                          << "        \"" << kStatusNames[status] << "\": "
                          << statuses[status];
            }
            std::cout << "\n      }\n    }"
                      << (package_index + 1u == package_ids.size() ? "\n" : ",\n");
        }

        std::cout << "  ],\n"
                  << "  \"totalImports\": " << total_imports << ",\n"
                  << "  \"totalResolutionCounts\": {";
        for (std::size_t status = 0u; status < total_statuses.size(); ++status) {
            std::cout << (status == 0u ? "\n" : ",\n")
                      << "    \"" << kStatusNames[status] << "\": "
                      << total_statuses[status];
        }
        std::cout << "\n  }\n}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UE3 package catalog inspection failed: " << error.what() << '\n';
        return 1;
    }
}
