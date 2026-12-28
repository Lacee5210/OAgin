import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import java.util.ArrayList;
import java.util.List;

/** Symbolize Android tombstone module-relative PCs against the exact APK ELF. */
public class Quake4CrashAddressAnalysis extends ghidra.app.script.GhidraScript {
    private static String instructionText(Instruction instruction) {
        return instruction.getAddress() + ": " + instruction.toString();
    }

    private void printX19Flow(Function function, Address target) {
        println("--- x19 data-flow instructions before the fault PC ---");
        AddressSet range = new AddressSet(function.getEntryPoint(), target);
        InstructionIterator iterator = currentProgram.getListing().getInstructions(range, true);
        List<String> matches = new ArrayList<>();
        int scanned = 0;
        while (iterator.hasNext()) {
            Instruction item = iterator.next();
            if (!function.getBody().contains(item.getAddress())) {
                continue;
            }
            scanned++;
            String text = item.toString().toLowerCase();
            if (text.contains("x19")) {
                matches.add(instructionText(item));
            }
        }
        println("Instructions in function up to PC: " + scanned);
        println("Instructions mentioning x19: " + matches.size());
        if (matches.size() <= 180) {
            for (String line : matches) println(line);
        } else {
            println("--- First 30 x19 instructions ---");
            for (int i = 0; i < 30; i++) println(matches.get(i));
            println("--- Last 150 x19 instructions before/at the fault ---");
            for (int i = matches.size() - 150; i < matches.size(); i++) {
                println(matches.get(i));
            }
            println("--- omitted " + (matches.size() - 180) + " x19 instructions ---");
        }
    }

    private void printReferences(Function function) {
        println("--- References to containing function entry ---");
        ReferenceIterator references =
                currentProgram.getReferenceManager().getReferencesTo(function.getEntryPoint());
        int count = 0;
        while (references.hasNext() && count < 80) {
            Reference reference = references.next();
            Address from = reference.getFromAddress();
            Function caller = currentProgram.getFunctionManager().getFunctionContaining(from);
            println(from + " type=" + reference.getReferenceType()
                    + " caller=" + (caller == null ? "unknown" : caller.getName()
                    + "@" + caller.getEntryPoint()));
            count++;
        }
        println("References emitted: " + count);
    }

    private void printNearbyInstructions(Address target, MemoryBlock block,
                                         int before, int after) {
        println("--- Nearby instructions ---");
        Address start = target.subtract(before);
        Address end = target.add(after);
        if (start.compareTo(block.getStart()) < 0) start = block.getStart();
        if (end.compareTo(block.getEnd()) > 0) end = block.getEnd();
        InstructionIterator iterator = currentProgram.getListing()
                .getInstructions(new AddressSet(start, end), true);
        int emitted = 0;
        while (iterator.hasNext() && emitted < 160) {
            Instruction item = iterator.next();
            println(instructionText(item));
            emitted++;
        }
        println("Nearby instruction count: " + emitted);
    }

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
                printNearbyInstructions(target, block, 512, 128);
                continue;
            }

            println("Containing function: " + function.getName()
                    + " entry=" + function.getEntryPoint()
                    + " body=" + function.getBody());
            printReferences(function);
            if (target.compareTo(function.getEntryPoint()) >= 0
                    && function.getBody().contains(target)) {
                printX19Flow(function, target);
            }

            DecompileResults result = decompiler.decompileFunction(function, 180, monitor);
            if (result != null && result.decompileCompleted()
                    && result.getDecompiledFunction() != null) {
                println("--- Decompiled function (up to 1600 lines) ---");
                String[] source = result.getDecompiledFunction().getC().split("\\r?\\n");
                int limit = Math.min(source.length, 1600);
                for (int i = 0; i < limit; i++) {
                    println(source[i]);
                }
                if (source.length > limit) {
                    println("... truncated " + (source.length - limit) + " additional lines");
                }
            } else {
                println("Decompiler status: " + (result == null ? "no result" : result.getErrorMessage()));
            }

            printNearbyInstructions(target, block, 512, 128);
        }

        decompiler.dispose();
        println("");
        println("Q4 crash address symbolication complete.");
    }
}
