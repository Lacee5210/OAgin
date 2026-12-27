import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.mem.MemoryBlock;

/** Symbolize Android tombstone module-relative PCs against the exact APK ELF. */
public class Quake4CrashAddressAnalysis extends ghidra.app.script.GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length == 0) {
            println("ERROR: supply at least one hexadecimal module-relative address.");
            return;
        }

        DecompInterface decompiler = new DecompInterface();
        decompiler.toggleCCode(true);
        decompiler.toggleSyntaxTree(true);
        decompiler.setSimplificationStyle("decompile");
        if (!decompiler.openProgram(currentProgram)) {
            println("ERROR: could not open current ELF in the decompiler.");
            return;
        }

        for (String value : args) {
            long offset = Long.decode(value);
            Address target = currentProgram.getAddressFactory()
                    .getDefaultAddressSpace().getAddress(offset);
            println("");
            println("===== CRASH ADDRESS " + value + " =====");
            println("Program: " + currentProgram.getName());
            println("Target: " + target);

            MemoryBlock block = currentProgram.getMemory().getBlock(target);
            if (block == null) {
                println("ERROR: address is outside all imported ELF memory blocks.");
                continue;
            }
            println("Memory block: " + block.getName()
                    + " [" + block.getStart() + " .. " + block.getEnd() + "]");

            Function function = currentProgram.getFunctionManager().getFunctionContaining(target);
            Instruction instruction = currentProgram.getListing().getInstructionContaining(target);
            if (function == null && instruction != null) {
                function = currentProgram.getFunctionManager().getFunctionContaining(instruction.getAddress());
            }

            if (instruction != null) {
                println("Instruction at PC: " + instruction);
            } else {
                println("Instruction at PC: not decoded at exact byte; showing nearby instructions.");
            }

            if (function == null) {
                println("Containing function: NOT IDENTIFIED BY AUTO-ANALYSIS");
            } else {
                println("Containing function: " + function.getName()
                        + " entry=" + function.getEntryPoint()
                        + " body=" + function.getBody());
                DecompileResults result = decompiler.decompileFunction(function, 90, monitor);
                if (result != null && result.decompileCompleted()
                        && result.getDecompiledFunction() != null) {
                    println("--- Decompiled function (first 220 lines) ---");
                    String[] source = result.getDecompiledFunction().getC().split("\\r?\\n");
                    int limit = Math.min(source.length, 220);
                    for (int i = 0; i < limit; i++) {
                        println(source[i]);
                    }
                    if (source.length > limit) {
                        println("... truncated " + (source.length - limit) + " additional lines");
                    }
                } else {
                    println("Decompiler status: " + (result == null ? "no result" : result.getErrorMessage()));
                }
            }

            println("--- Nearby instructions ---");
            Address start = target.subtract(48);
            Address end = target.add(80);
            if (start.compareTo(block.getStart()) < 0) start = block.getStart();
            if (end.compareTo(block.getEnd()) > 0) end = block.getEnd();
            InstructionIterator iterator = currentProgram.getListing()
                    .getInstructions(new AddressSet(start, end), true);
            int emitted = 0;
            while (iterator.hasNext() && emitted < 48) {
                Instruction item = iterator.next();
                println(item.getAddress() + ": " + item);
                emitted++;
            }
        }

        decompiler.dispose();
        println("");
        println("Q4 crash address symbolication complete.");
    }
}
