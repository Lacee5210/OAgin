from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_BASE = (
    "serioussam-runtime/src/main/jni/SeriousSam/"
    "Serious-Engine/Sources/Engine/Base"
)


class SeriousSamWindowsLinkerPragmaTests(unittest.TestCase):
    def test_memory_library_pragmas_are_windows_only(self) -> None:
        source = (ROOT / ENGINE_BASE / "Memory.cpp").read_text(encoding="utf-8")
        expected = (
            '#if defined(_WIN32)\n'
            '  #ifndef NDEBUG\n'
            '    // include this for debug version of operator new\n'
            '    #pragma comment (lib, "msvcrtd.lib")\n'
            '  #endif\n'
            '\n'
            '  // include user32 library (because of message box)\n'
            '  #pragma comment (lib, "user32.lib")\n'
            '#endif'
        )
        self.assertIn(expected, source)

    def test_multimedia_timer_pragma_is_windows_only(self) -> None:
        source = (ROOT / ENGINE_BASE / "Timer.cpp").read_text(encoding="utf-8")
        expected = (
            '// link with Win-MultiMedia only for native Windows builds\n'
            '#if defined(_WIN32)\n'
            '  #pragma comment(lib, "winmm.lib")\n'
            '#endif'
        )
        self.assertIn(expected, source)

    def test_endian_byte_swap_does_not_depend_on_hidden_std_swap(self) -> None:
        source = (ROOT / (
            "serioussam-runtime/src/main/jni/SeriousSam/"
            "Serious-Engine/Sources/Engine/Light/LayerMixer.cpp"
        )).read_text(encoding="utf-8")
        start = source.index("void SwapEndianess(T &var)")
        open_brace = source.index("{", start)
        depth = 0
        end = None
        for position in range(open_brace, len(source)):
            if source[position] == "{":
                depth += 1
            elif source[position] == "}":
                depth -= 1
                if depth == 0:
                    end = position + 1
                    break
        self.assertIsNotNone(end, "SwapEndianess function has no closing brace")
        body = source[start:end]
        self.assertIn(
            "const unsigned char tmpByte = varArray[sizeof(var) - 1 - i];",
            body,
        )
        self.assertIn("varArray[i] = tmpByte;", body)
        self.assertNotIn("std::swap", body)


if __name__ == "__main__":
    unittest.main()
