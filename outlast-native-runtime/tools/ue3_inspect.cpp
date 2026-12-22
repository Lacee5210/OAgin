#include "outlast/ue3/package_reader.hpp"
#include "outlast/ue3/object_graph.hpp"

#include <exception>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
    bool verify_all_blocks = false;
    if (argc == 3 && std::string(argv[2]) == "--verify-all-blocks") {
        verify_all_blocks = true;
    } else if (argc != 2) {
        std::cerr << "usage: outlast_ue3_inspect <package.upk> [--verify-all-blocks]\n";
        return 2;
    }

    try {
        const outlast::ue3::PackageReader reader(argv[1]);
        const auto& summary = reader.summary();
        const auto verification = verify_all_blocks
            ? reader.verify_all_blocks()
            : outlast::ue3::BlockVerification{};
        const auto names = reader.read_name_table();
        const auto imports = reader.read_import_table(names);
        const auto exports = reader.read_export_table(names);
        const auto dependencies = reader.read_dependency_table();
        const auto object_graph = outlast::ue3::build_package_object_graph(
            summary, imports, exports, dependencies);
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
                  << "  \"headerSize\": " << summary.header_size << ",\n"
                  << "  \"nameOffset\": " << summary.name_offset << ",\n"
                  << "  \"exportOffset\": " << summary.export_offset << ",\n"
                  << "  \"importOffset\": " << summary.import_offset << ",\n"
                  << "  \"dependsOffset\": " << summary.depends_offset << ",\n"
                  << "  \"engineVersion\": " << summary.engine_version << ",\n"
                  << "  \"cookerVersion\": " << summary.cooker_version << ",\n"
                  << "  \"u3Unk60\": " << summary.u3_unk60 << ",\n"
                  << "  \"compressionFlags\": " << summary.compression_flags << ",\n"
                  << "  \"chunkCount\": " << summary.chunks.size() << ",\n"
                  << "  \"blockCount\": " << blocks << ",\n"
                  << "  \"blockVerificationAttempted\": "
                  << (verify_all_blocks ? "true" : "false") << ",\n"
                  << "  \"verifiedBlockCount\": " << verification.verified_block_count << ",\n"
                  << "  \"verifiedUncompressedBytes\": "
                  << verification.verified_uncompressed_bytes << ",\n"
                  << "  \"nameCount\": " << names.size() << ",\n"
                  << "  \"importCount\": " << imports.size() << ",\n"
                  << "  \"exportCount\": " << exports.size() << ",\n"
                  << "  \"dependencyEntryCount\": " << dependencies.entries.size() << ",\n"
                  << "  \"dependencyReferenceCount\": " << dependency_references << ",\n"
                  << "  \"dependencyTableBytes\": " << dependencies.bytes_consumed << ",\n"
                  << "  \"dependencyTrailingHeaderBytes\": "
                  << dependencies.trailing_header_bytes << ",\n"
                  << "  \"objectGraphImportNodeCount\": " << object_graph.import_node_count << ",\n"
                  << "  \"objectGraphExportNodeCount\": " << object_graph.export_node_count << ",\n"
                  << "  \"objectGraphEdgeCount\": " << object_graph.edges.size() << ",\n"
                  << "  \"exportTableParsed\": true,\n"
                  << "  \"dependencyTableParsed\": true\n"
                  << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "UE3 package inspection failed: " << error.what() << '\n';
        return 1;
    }
}
