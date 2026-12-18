from __future__ import annotations
import hashlib, io, json, pathlib, tarfile, tempfile, unittest, importlib.util
ROOT=pathlib.Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("q2repro_release_verify",ROOT/"scripts/verify_q2repro_core_release.py")
if SPEC is None or SPEC.loader is None: raise RuntimeError("Could not import Q2REPRO release verifier.")
verify=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(verify)

def manifest_for(files):
    return {
      "schemaVersion":1,"engineId":"q2repro","engine":"Q2REPRO Quake II Enhanced",
      "sourceCommit":verify.UPSTREAM,"rereleaseGameCommit":verify.GAME,"q2protoCommit":verify.Q2PROTO,
      "sdlVersion":verify.SDL_VERSION,"sdlSourceArchiveSha256":verify.SDL_SHA,
      "sdlJavaPackage":"com.oagin.q2repro.sdl","sdlNativeJniPrefix":"com_oagin_q2repro_sdl",
      "sdlJniNamespaceRelocated":True,"androidGles3RendererConfigured":True,"renderer":"GLES3",
      "nativeBuildAbi":"arm64-v8a","nativeBuildNdkVersion":verify.NDK,"androidApi":29,
      "nativeBuildCompleted":True,"nativeSonameInventoryVerified":True,"native16kAligned":True,
      "nativeLibrariesPackagedVerified":True,"nativeLibrariesExpected":list(verify.LIBS),
      "nativeLibrariesPackaged":list(verify.LIBS),
      "nativeLibrarySha256":{n:hashlib.sha256(files[verify.NATIVE+"/"+n]).hexdigest() for n in verify.LIBS},
      "commercialGameDataBundled":False,"gameDataDirectories":["baseq2"],
      "requiredGameFiles":["baseq2/pak0.pak"],"gameDataFormat":"Quake II Enhanced / KEX rerelease",
      "externalModsEnabled":False,"androidDeviceSmokeTested":False,
      "buildNotes":"Android ARM64 Q2REPRO Core; device launch unverified."
    }

def make_archive(root,extra=None,link=False,pax=False):
    build=50375427361; archive=root/verify.archive_name(build)
    files={
      verify.MANIFEST:b"{}",
      verify.ROOT_PATH+"/assets/q2repro/UPSTREAM-README.md":b"Q2REPRO source readme",
      verify.LICENSES+"/Q2REPRO-LICENSE":b"GPL license",
      verify.LICENSES+"/SDL3-LICENSE.txt":b"zlib license"
    }
    for n in verify.LIBS: files[verify.NATIVE+"/"+n]=("test ELF "+n).encode()
    if extra: files[extra[0]]=extra[1]
    files[verify.MANIFEST]=(json.dumps(manifest_for(files))+"\n").encode()
    dirs={str(p) for name in files for p in pathlib.PurePosixPath(name).parents if str(p) not in ("",".")}
    with tarfile.open(archive,"w:gz",format=tarfile.PAX_FORMAT if pax else tarfile.USTAR_FORMAT) as tar:
      for name in sorted(dirs):
        info=tarfile.TarInfo(name+"/"); info.type=tarfile.DIRTYPE; info.mode=0o755; tar.addfile(info)
      for name,data in files.items():
        info=tarfile.TarInfo(name); info.size=len(data); info.mode=0o644
        if pax and name==verify.MANIFEST: info.pax_headers={"comment":"forbidden"}
        tar.addfile(info,io.BytesIO(data))
      if link:
        info=tarfile.TarInfo("q2repro-runtime/src/main/symlink"); info.type=tarfile.SYMTYPE
        info.linkname="../assets"; tar.addfile(info)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum=root/(archive.name+".sha256"); checksum.write_text(f"{digest}  {archive.name}\n",encoding="ascii")
    return archive,checksum

class Q2ReproCoreReleaseTests(unittest.TestCase):
    def test_valid_core_and_checksum_match_store_contract(self):
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d))
        result=verify.inspect_archive_pair(archive,checksum,50375427361)
        self.assertEqual("q2repro",result["engineId"])
        self.assertEqual(["baseq2/pak0.pak"],result["requiredGameFiles"])
        self.assertFalse(result["commercialGameDataBundled"])
        self.assertEqual(set(verify.LIBS),set(result["nativeLibraries"]))

    def test_rejects_checksum_mismatch(self):
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d))
        checksum.write_text("0"*64+"  "+archive.name+"\n",encoding="ascii")
        with self.assertRaisesRegex(ValueError,"does not match"):
          verify.inspect_archive_pair(archive,checksum,50375427361)

    def test_rejects_missing_library(self):
      with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d); archive,checksum=make_archive(root); replacement=root/"other.tar.gz"
        with tarfile.open(archive,"r:gz") as src,tarfile.open(replacement,"w:gz",format=tarfile.USTAR_FORMAT) as dst:
          for m in src:
            if m.name.endswith("/libq2repro.so"): continue
            dst.addfile(m,src.extractfile(m) if m.isfile() else None)
        archive.unlink(); replacement.rename(archive)
        checksum.write_text(f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n",encoding="ascii")
        with self.assertRaisesRegex(ValueError,"Missing required Core files"):
          verify.inspect_archive_pair(archive,checksum,50375427361)

    def test_rejects_extra_classic_pak(self):
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d),extra=(verify.ROOT_PATH+"/assets/q2repro/pak1.pak",b"blocked"))
        with self.assertRaisesRegex(ValueError,"Unexpected Core payload file"):
          verify.inspect_archive_pair(archive,checksum,50375427361)

    def test_rejects_symlink_and_pax(self):
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d),link=True)
        with self.assertRaisesRegex(ValueError,"Unsupported TAR entry type"):
          verify.inspect_archive_pair(archive,checksum,50375427361)
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d),pax=True)
        with self.assertRaisesRegex(ValueError,"PAX metadata"):
          verify.inspect_archive_pair(archive,checksum,50375427361)

    def test_rejects_traversal(self):
      with tempfile.TemporaryDirectory() as d:
        archive,checksum=make_archive(pathlib.Path(d),extra=("../escape",b"blocked"))
        with self.assertRaisesRegex(ValueError,"Path traversal"):
          verify.inspect_archive_pair(archive,checksum,50375427361)

if __name__=="__main__": unittest.main()
