from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NfsMwCatalogueTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_nfs_is_discoverable_but_has_no_playable_adapter(self):
        registry = self.read("app/src/main/java/com/oagin/app/engine/EngineRegistry.java")
        catalog = self.read("app/src/main/java/com/oagin/app/catalog/GameCatalog.java")
        descriptor = self.read("app/src/main/java/com/oagin/app/engine/EngineDescriptor.java")
        self.assertIn('new EngineDescriptor("nfsmw"', registry)
        self.assertIn('"nfsmw2005", "Need for Speed: Most Wanted (2005) PC / Black Edition"', catalog)
        self.assertIn('arr("Speed.exe")', catalog)
        self.assertIn('"exact Black Edition executable compatibility remain pending"', registry)
        self.assertIn("return false;", descriptor.split("isRuntimeBundled()", 1)[1].split("\n", 1)[0])
        self.assertNotIn("NfsmwRuntimeAdapter", registry)
        self.assertIn("docs/NFSMW_ANDROID_INTEGRATION.md", self.read("BUILD_STATUS.md"))

    def test_nfs_integration_plan_requires_local_executable_hash_and_keeps_data_out_of_releases(self):
        document = self.read("docs/NFSMW_ANDROID_INTEGRATION.md")
        self.assertIn(
            "80774c2e5d619b4f120b48d4462896fd504c263399d203a238769cffde1d253c",
            document,
        )
        self.assertIn("Black Edition remains unverified", document)
        self.assertIn("generated translation", document)
        self.assertIn("must not bundle", document)
        self.assertIn("dedicated engine-only workflow", document)


if __name__ == "__main__":
    unittest.main()
