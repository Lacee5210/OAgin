from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AppUpdateIntegrationTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_android_manifest_declares_user_approved_package_install_flow(self):
        manifest = self.read("app/src/main/AndroidManifest.xml")
        self.assertIn("android.permission.INTERNET", manifest)
        self.assertIn("android.permission.REQUEST_INSTALL_PACKAGES", manifest)
        self.assertIn('android:name=".updates.AppUpdateInstallReceiver"', manifest)
        self.assertIn('android:exported="false"', manifest)

    def test_app_checks_public_latest_release_on_startup_and_in_settings(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertIn("checkForAppUpdates(false)", activity)
        self.assertIn("checkForAppUpdates(true)", activity)
        self.assertIn("renderAppUpdateSettingsCard()", activity)
        self.assertIn("renderAppUpdateBanner()", activity)
        self.assertIn("AppUpdateRepository.fetchLatestRelease", activity)

    def test_apk_is_downloaded_checked_and_bound_to_installed_package(self):
        repository = self.read("app/src/main/java/com/oagin/app/updates/AppUpdateRepository.java")
        self.assertIn('"/releases?per_page=100&page="', repository)
        self.assertIn("OAgin-v", repository)
        self.assertIn(".sha256", repository)
        self.assertIn("GitHubCoreRepository.downloadAsset", repository)
        self.assertIn("GitHubCoreRepository.downloadSmallAsset", repository)
        self.assertIn("The downloaded OAgin APK failed SHA-256 verification", repository)
        self.assertIn("context.getPackageName()", repository)
        self.assertIn("getLongVersionCode()", repository)
        self.assertIn("signingCertificates(installed).equals(signingCertificates(candidate))", repository)

    def test_activity_has_one_lifecycle_teardown_and_closes_update_executor(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        self.assertEqual(1, activity.count("@Override protected void onDestroy()"))
        teardown_start = activity.index("@Override protected void onDestroy()")
        teardown_end = activity.index("super.onDestroy();", teardown_start)
        teardown = activity[teardown_start:teardown_end]
        self.assertIn("appUpdateExecutor.shutdownNow()", teardown)
        self.assertIn("executor.shutdownNow()", teardown)
        self.assertIn("coreExecutor.shutdownNow()", teardown)
        self.assertIn("runtimeStatusExecutor.shutdownNow()", teardown)

    def test_android_package_installer_is_started_only_after_explicit_user_action(self):
        activity = self.read("app/src/main/java/com/oagin/app/MainActivity.java")
        receiver = self.read("app/src/main/java/com/oagin/app/updates/AppUpdateInstallReceiver.java")
        self.assertIn("private void installDownloadedAppUpdate()", activity)
        self.assertIn("action.setOnClickListener", activity)
        self.assertIn("installer.createSession(params)", activity)
        self.assertIn("session.commit(callback.getIntentSender())", activity)
        self.assertIn("Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES", activity)
        self.assertIn("PackageInstaller.STATUS_PENDING_USER_ACTION", receiver)
        self.assertIn("context.startActivity(confirmation)", receiver)

    def test_app_update_documentation_covers_release_asset_contract(self):
        docs = self.read("docs/APP_UPDATES.md")
        self.assertIn("OAgin-v<version>-Android-ARM64-debug.apk", docs)
        self.assertIn("SHA-256", docs)
        self.assertIn("PackageInstaller", docs)


if __name__ == "__main__":
    unittest.main()
