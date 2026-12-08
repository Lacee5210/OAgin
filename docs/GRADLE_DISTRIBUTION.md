# Vendored Gradle distribution

OAgin pins Gradle 9.6.0. The official GitHub Release archive is stored at:

`gradle/distributions/gradle-9.6.0-bin.zip`

SHA-256:
`bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01`

The binary archive is tracked with Git LFS because it is larger than GitHub's regular Git blob limit. To populate or refresh it, run the **Vendor Gradle distribution** workflow from the repository's Actions tab (Actions -> Vendor Gradle distribution -> Run workflow). The workflow downloads the official Gradle GitHub Release asset, verifies the pinned SHA-256, tests the ZIP archive, then commits and pushes the file through Git LFS.

After cloning the repository, install Git LFS and fetch LFS objects:

```bash
git lfs install
git lfs pull
```

The OAgin `gradlew` and `gradlew.bat` launchers prefer this repository-local archive and verify its SHA-256 before extraction. If the archive is not present, they fall back to the official Gradle GitHub Release URL (also checksum-verified).

Git LFS storage and bandwidth must be enabled and available for this private repository. The workflow fails rather than committing a fake or incomplete archive if Git LFS upload is unavailable.
