#include "outlast/ue3/package_reader.hpp"

#include <exception>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: outlast_ue3_inspect <package.upk>\n";
        return 2;
    }

    try {
        const outlast::ue3::PackageReader reader(argv[1]);
        const auto& summary = reader.summary();
        const auto names = reader.read_name_table();
        const auto imports = reader.read_import_table(names);
        const auto exports = reader.read_export_table(names);
        const auto dependencies = reader.read_dependency_table();
        std::size_t dependency_references = 0u;
        for (const auto& entry : dependencies.entries) {
            dependency_references += entry.package_indices.size();
        }

        std::size_t blocks = 0u;
        for (const auto& chunk : summary.chunks) {
            blocks += chunk.blocks.size();
        }

        std::cout << "{\n"
                  << "  \"fileVersion\": " << summary.file_version << ",\n"
                  << "  \"licenseeVersion\": " << summary.licensee_version << ",\n"
                  << "  \"compressionFlags\": " << summary.compression_flags << ",\n"
                  << "  \"chunkCount\": " << summary.chunks.size() << ",\n"
                  << "  \"blockCount\": " << blocks << ",\n"
                  << "  \"nameCount\": " << names.size() << ",\n"
                  << "  \"importCount\": " << imports.size() << ",\n"
                  << "  \"exportCount\": " << exports.size() << ",\n"
                  << "  \"dependencyEntryCount\": " << dependencies.entries.size() << ",\n"
                  << "  \"dependencyReferenceCount\": " << dependency_references << ",\n"
                  << "  \"dependencyTableBytes\": " << dependencies.bytes_consumed << ",\n"
                  << "  \"dependencyTrailingHeaderBytes\": " << dependencies.trailing_header_bytes << ",\n"
                  << "  \"u3Unk60\": " << summary.u3_unk60 << ",\n"
                  << "  \"exportTableParsed\": true,\n"
                  << "  \"dependencyTableParsed\": true\n"
                  << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UE3 package inspection failed: " << error.what() << '\n';
        return 1;
    }
}
