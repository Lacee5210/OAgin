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
                  << "  \"exportCount\": " << summary.export_count << ",\n"
                  << "  \"exportTableParsed\": false\n"
                  << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UE3 package inspection failed: " << error.what() << '\n';
        return 1;
    }
}
