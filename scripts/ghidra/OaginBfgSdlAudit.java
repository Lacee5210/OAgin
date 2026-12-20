// Ghidra headless audit for the BFG SDL startup call path.
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.HashSet;
import java.util.Set;

public class OaginBfgSdlAudit extends ghidra.app.script.GhidraScript {
    private void dumpFunction(Function function, PrintWriter out, DecompInterface decompiler) {
        if (function == null) return;
        out.println();
        out.println("FUNCTION " + function.getName() + " @ " + function.getEntryPoint());
        out.println("BODY " + function.getBody());
        InstructionIterator instructions =
            currentProgram.getListing().getInstructions(function.getBody(), true);
        int count = 0;
        while (instructions.hasNext() && count < 240) {
            Instruction instruction = instructions.next();
            out.println(instruction.getAddress() + "  " + instruction);
            count++;
        }
        if (instructions.hasNext()) out.println("DISASSEMBLY_TRUNCATED=true");
        try {
            DecompileResults result = decompiler.decompileFunction(function, 60, monitor);
            if (result != null && result.decompileCompleted() && result.getDecompiledFunction() != null) {
                out.println("DECOMPILED_C_BEGIN");
                out.println(result.getDecompiledFunction().getC());
                out.println("DECOMPILED_C_END");
            } else {
                out.println("DECOMPILER_STATUS=" + (result == null ? "no-result" : result.getErrorMessage()));
            }
        } catch (Exception failure) {
            out.println("DECOMPILER_EXCEPTION=" + failure);
        }
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 1) throw new IllegalArgumentException("Expected one output report path.");
        File report = new File(args[0]);
        File parent = report.getParentFile();
        if (parent != null) parent.mkdirs();
        DecompInterface decompiler = new DecompInterface();
        decompiler.openProgram(currentProgram);
        Set<String> dumped = new HashSet<String>();
        try (PrintWriter out = new PrintWriter(new FileWriter(report))) {
            out.println("PROGRAM=" + currentProgram.getName());
            out.println("LANGUAGE=" + currentProgram.getLanguageID());
            out.println("COMPILER=" + currentProgram.getCompilerSpec().getCompilerSpecID());
            out.println("IMAGE_BASE=" + currentProgram.getImageBase());

            byte[] needle = "SDL2 API found!".getBytes("US-ASCII");
            Address hit = currentProgram.getMemory().findBytes(
                currentProgram.getMinAddress(), needle, null, monitor, true);
            out.println("SDL2_API_FOUND_STRING=" + (hit == null ? "NOT_FOUND" : hit));
            if (hit == null) {
                throw new IllegalStateException("Expected SDL2 API marker is missing from the built BFG ELF.");
            }

            ReferenceIterator refs = currentProgram.getReferenceManager().getReferencesTo(hit);
            int referenceCount = 0;
            while (refs.hasNext()) {
                    Reference ref = refs.next();
                    referenceCount++;
                    Function function = currentProgram.getFunctionManager()
                        .getFunctionContaining(ref.getFromAddress());
                    out.println("SDL2_STRING_XREF=" + ref.getFromAddress()
                        + " TYPE=" + ref.getReferenceType()
                        + " FUNCTION=" + (function == null ? "unknown" : function.getName()));
                    if (function != null && dumped.add(function.getEntryPoint().toString())) {
                        dumpFunction(function, out, decompiler);
                    }
            }
            out.println("SDL2_STRING_XREF_COUNT=" + referenceCount);
            if (referenceCount == 0 || dumped.isEmpty()) {
                throw new IllegalStateException("Ghidra found the SDL marker but no containing function xref.");
            }
            out.println("AUDIT_COMPLETE=true");
        } finally {
            decompiler.dispose();
        }
        println("Ghidra BFG SDL audit written to " + report.getAbsolutePath());
    }
}
