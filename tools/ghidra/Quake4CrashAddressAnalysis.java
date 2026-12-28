import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Data;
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

    private void printRegisterFlow(Function function, Address target,
                                   String register, boolean showWriters) {
        println("--- " + register + " data-flow instructions before the fault PC ---");
        AddressSet range = new AddressSet(function.getEntryPoint(), target);
        InstructionIterator iterator = currentProgram.getListing().getInstructions(range, true);
        List<Instruction> instructions = new ArrayList<>();
        List<Integer> mentions = new ArrayList<>();
        List<Integer> writers = new ArrayList<>();
        String wide = register.toLowerCase();
        String narrow = wide.startsWith("x") ? "w" + wide.substring(1) : wide;

        while (iterator.hasNext()) {
            Instruction item = iterator.next();
            if (!function.getBody().contains(item.getAddress())) {
                continue;
            }
            int index = instructions.size();
            instructions.add(item);
            String assembly = item.toString().toLowerCase();
            if (assembly.contains(wide) || assembly.contains(narrow)) {
                mentions.add(index);
            }

            // AArch64 data-processing/load instructions place the destination
            // in operand zero. LDP writes both of its first two registers.
            // Store and compare instructions only read their first register.
            String noAddress = assembly;
            int colon = noAddress.indexOf(':');
            if (colon >= 0) {
                noAddress = noAddress.substring(colon + 1).trim();
            }
            int firstSpace = noAddress.indexOf(' ');
            if (firstSpace >= 0) {
                String mnemonic = noAddress.substring(0, firstSpace).trim();
                String operands = noAddress.substring(firstSpace + 1).trim();
                String[] parts = operands.split(",");
                String first = parts.length > 0 ? parts[0].trim() : "";
                String second = parts.length > 1 ? parts[1].trim() : "";
                boolean readOnly = mnemonic.startsWith("st")
                        || mnemonic.equals("cmp") || mnemonic.equals("cmn")
                        || mnemonic.equals("tst") || mnemonic.equals("tbz")
                        || mnemonic.equals("tbnz") || mnemonic.equals("prfm");
                boolean writesFirst = !readOnly && (first.equals(wide) || first.equals(narrow));
                boolean writesSecondPair = (mnemonic.equals("ldp") || mnemonic.equals("ldpsw"))
                        && (second.equals(wide) || second.equals(narrow));
                if (writesFirst || writesSecondPair) {
                    writers.add(index);
                }
            }
        }

        println("Instructions in function up to PC: " + instructions.size());
        println("Instructions mentioning " + register + "/" + narrow + ": " + mentions.size());
        for (int index : mentions) {
            println(instructionText(instructions.get(index)));
        }

        if (showWriters) {
            println("--- Instructions that write " + register + "/" + narrow + " ---");
            println("Writer candidates: " + writers.size());
            int startWriter = Math.max(0, writers.size() - 40);
            for (int writerIndex = startWriter; writerIndex < writers.size(); writerIndex++) {
                int index = writers.get(writerIndex);
                int contextStart = Math.max(0, index - 6);
                int contextEnd = Math.min(instructions.size() - 1, index + 2);
                println("### Writer candidate " + (writerIndex + 1) + "/" + writers.size()
                        + " at " + instructions.get(index).getAddress());
                for (int context = contextStart; context <= contextEnd; context++) {
                    println((context == index ? ">> " : "   ")
                            + instructionText(instructions.get(context)));
                }
            }
            if (writers.size() > 40) {
                println("Earlier writer candidates omitted: " + (writers.size() - 40));
            }
        }
    }

    private void printCallSiteContext(Address from) {
        MemoryBlock block = currentProgram.getMemory().getBlock(from);
        Instruction instruction = currentProgram.getListing().getInstructionContaining(from);
        println("--- Direct caller call-site context ---");
        println("Reference address: " + from);
        println("Call instruction: " + (instruction == null ? "not decoded" : instructionText(instruction)));
        if (block != null) {
            printNearbyInstructions(from, block, 128, 48);
        }
    }

    private void printDataAddressDetails(long offset, String label) {
        Address address = currentProgram.getAddressFactory()
                .getDefaultAddressSpace().getAddress(offset);
        println("--- " + label + " ---");
        println("Address: " + address);
        MemoryBlock block = currentProgram.getMemory().getBlock(address);
        println("Memory block: " + (block == null ? "outside imported memory" : block.getName()));
        ghidra.program.model.symbol.Symbol symbol =
                currentProgram.getSymbolTable().getPrimarySymbol(address);
        println("Primary symbol: " + (symbol == null ? "none" : symbol.getName()
                + " @ " + symbol.getAddress()));
        Data data = currentProgram.getListing().getDataContaining(address);
        println("Defined data: " + (data == null ? "not defined by auto-analysis"
                : data.getDataType().getName() + " length=" + data.getLength()
                + " start=" + data.getAddress()));
        ReferenceIterator references =
                currentProgram.getReferenceManager().getReferencesTo(address);
        int count = 0;
        while (references.hasNext() && count < 80) {
            Reference reference = references.next();
            Function caller = currentProgram.getFunctionManager()
                    .getFunctionContaining(reference.getFromAddress());
            println("xref " + reference.getFromAddress()
                    + " type=" + reference.getReferenceType()
                    + " from=" + (caller == null ? "unknown" : caller.getName()
                    + "@" + caller.getEntryPoint()));
            count++;
        }
        println("Data xrefs emitted: " + count);
        if (block != null) {
            printNearbyInstructions(address, block, 64, 64);
        }
    }

    private void printControlFlowIntoCrashRegion(Function function, Address target) {
        println("--- Control-flow edges within +/- 4 KiB of the fault ---");
        Address regionStart = target.subtract(0x1000);
        Address regionEnd = target.add(0x1000);
        InstructionIterator iterator = currentProgram.getListing()
                .getInstructions(function.getBody(), true);
        int matches = 0;
        while (iterator.hasNext()) {
            Instruction instruction = iterator.next();
            Address[] flows = instruction.getFlows();
            if (flows == null || flows.length == 0) {
                continue;
            }
            Address fallThrough = instruction.getFallThrough();
            boolean fallThroughNearby = fallThrough != null
                    && fallThrough.compareTo(regionStart) >= 0
                    && fallThrough.compareTo(regionEnd) <= 0;
            for (Address flow : flows) {
                if (flow != null && flow.compareTo(regionStart) >= 0
                        && flow.compareTo(regionEnd) <= 0) {
                    println(instructionText(instruction) + " -> " + flow);
                    matches++;
                }
            }
            if (fallThroughNearby) {
                println(instructionText(instruction) + " fall-through -> " + fallThrough);
                matches++;
            }
        }
        println("Nearby control-flow edges: " + matches);
    }

    private void printCallerExpression(Function caller, Function callee,
                                       DecompInterface decompiler) {
        DecompileResults result = decompiler.decompileFunction(caller, 180, monitor);
        if (result == null || !result.decompileCompleted()
                || result.getDecompiledFunction() == null) {
            println("Caller decompilation unavailable: "
                    + (result == null ? "no result" : result.getErrorMessage()));
            return;
        }
        String[] source = result.getDecompiledFunction().getC().split("\\r?\\n");
        println("--- Decompiled caller expression for " + callee.getName() + " ---");
        List<Integer> lines = new ArrayList<>();
        for (int i = 0; i < source.length; i++) {
            if (source[i].contains(callee.getName())) {
                lines.add(i);
            }
        }
        println("Call expressions matched: " + lines.size());
        for (int line : lines) {
            int start = Math.max(0, line - 8);
            int end = Math.min(source.length - 1, line + 8);
            for (int i = start; i <= end; i++) {
                println((i == line ? ">> " : "   ") + (i + 1) + ": " + source[i]);
            }
        }
    }

    private void printReferences(Function function, DecompInterface decompiler) {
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
            if (caller != null && reference.getReferenceType().isCall()) {
                printCallSiteContext(from);
                printCallerExpression(caller, function, decompiler);
            }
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
            printReferences(function, decompiler);
            if (target.compareTo(function.getEntryPoint()) >= 0
                    && function.getBody().contains(target)) {
                printRegisterFlow(function, target, "x19", true);
                printRegisterFlow(function, target, "x20", true);
                printDataAddressDetails(0x38350bf3L, "x20 final add target");
                printDataAddressDetails(0x38350bf0L, "x19 derived global address");
                if (target.getOffset() == 0x304788L) {
                    printDataAddressDetails(0x435c798L, "alternate caller renderer context global");
                }
                printControlFlowIntoCrashRegion(function, target);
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
