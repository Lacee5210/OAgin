# Ghidra headless post-script; compatible with Ghidra's Jython 2.7 runtime.
# Exports only analysis metadata to the private runner cache; it does not modify inputs.
import json
import os
import re

script_args = getScriptArgs()
if len(script_args) != 1:
    raise Exception("Expected exactly one private report directory argument.")

report_root = os.path.abspath(script_args[0])
if not os.path.isdir(report_root):
    os.makedirs(report_root)

program_name = str(currentProgram.getName())
safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", program_name)
if not safe_name:
    safe_name = "program"

function_rows = []
function_manager = currentProgram.getFunctionManager()
for function in function_manager.getFunctions(True):
    params = []
    for parameter in function.getParameters():
        try:
            data_type = str(parameter.getDataType().getDisplayName())
        except Exception:
            data_type = "unknown"
        params.append({
            "name": str(parameter.getName()),
            "type": data_type
        })
    try:
        return_type = str(function.getReturnType().getDisplayName())
    except Exception:
        return_type = "unknown"
    try:
        calling_convention = str(function.getCallingConventionName())
    except Exception:
        calling_convention = "unknown"
    function_rows.append({
        "name": str(function.getName()),
        "entry": str(function.getEntryPoint()),
        "callingConvention": calling_convention,
        "returnType": return_type,
        "parameters": params,
        "thunk": bool(function.isThunk())
    })

try:
    language_id = str(currentProgram.getLanguageID())
except Exception:
    language_id = "unknown"
try:
    compiler_id = str(currentProgram.getCompilerSpec().getCompilerSpecID())
except Exception:
    compiler_id = "unknown"

summary = {
    "schemaVersion": 1,
    "program": program_name,
    "languageId": language_id,
    "compilerSpec": compiler_id,
    "functionCount": len(function_rows),
    "functions": function_rows
}
output_path = os.path.join(report_root, "summary_" + safe_name + ".json")
with open(output_path, "w") as output_file:
    json.dump(summary, output_file, indent=2, sort_keys=True)
    output_file.write("\n")
print("OAgin Ghidra summary exported: " + output_path)
