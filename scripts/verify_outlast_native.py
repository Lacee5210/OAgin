#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys
from pathlib import Path

EXPECTED = {'libmain.so', 'libSDL2.so'}
SYSTEM = {'libandroid.so','libc.so','libdl.so','libm.so','liblog.so','libz.so','libEGL.so',
          'libGLESv1_CM.so','libGLESv2.so','libGLESv3.so','libOpenSLES.so','libaaudio.so',
          'libvulkan.so','libjnigraphics.so','libmediandk.so','libnativewindow.so','libsync.so',
          'libatomic.so','libc++_shared.so','libunwind.so'}
LEGACY = (b'org/libsdl/app/', b'org.libsdl.app.', b'org_libsdl_app',
          b'Java_ch_plum_outlast_', b'ch/plum/outlast/')
NETWORK = ('socket','connect','send','sendto','recv','recvfrom','bind','listen','accept','getaddrinfo')

def run(tool: str, *args: str) -> str:
    return subprocess.run([tool,*args],check=True,text=True,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT).stdout

def inspect(path: Path, readelf: str) -> tuple[list[str],set[str]]:
    failures=[]
    header=run(readelf,'-h',str(path))
    for pattern,label in ((r'Class:\s+ELF64','ELF64'),(r"Data:\s+2's complement, little endian",'little-endian'),
                          (r'Machine:\s+AArch64','AArch64'),(r'Type:\s+DYN','ET_DYN')):
        if not re.search(pattern,header): failures.append('missing '+label)
    phdr=run(readelf,'-lW',str(path))
    loads=[line for line in phdr.splitlines() if re.match(r'\s*LOAD\s',line)]
    if not loads: failures.append('no PT_LOAD segments')
    load_ranges=[]; relro_ends=[]
    for line in phdr.splitlines():
        fields=line.split()
        if not fields: continue
        try:
            if fields[0]=='LOAD' and len(fields)>=7:
                start=int(fields[2],16); size=int(fields[5],16); align=int(fields[-1],16)
                load_ranges.append((start,size))
                if align<0x4000 or align%0x4000: failures.append(f'PT_LOAD alignment below 16 KB ({align:#x})')
            elif fields[0]=='GNU_RELRO' and len(fields)>=7:
                relro_ends.append(int(fields[2],16)+int(fields[5],16))
        except (ValueError,IndexError): failures.append('unparseable ELF program header')
    for end in relro_ends:
        if end%0x4000 and not any(start<=end-1 and start+size==end for start,size in load_ranges):
            failures.append(f'GNU_RELRO end is not a safe 16 KB boundary ({end:#x})')
    dynamic=run(readelf,'-d',str(path))
    soname=re.search(r'SONAME.*\[([^]]+)\]',dynamic)
    if not soname or soname.group(1)!=path.name: failures.append('DT_SONAME mismatch')
    needed=set(re.findall(r'Shared library: \[([^]]+)\]',dynamic))
    return failures,needed

def main() -> int:
    p=argparse.ArgumentParser(description='Verify the isolated Outlast Android ARM64 native bundle.')
    p.add_argument('--directory',type=Path,required=True); p.add_argument('--readelf',default='llvm-readelf')
    p.add_argument('--manifest',type=Path); a=p.parse_args()
    if not a.directory.is_dir(): print('FAIL: native directory missing',file=sys.stderr); return 2
    actual={x.name for x in a.directory.glob('*.so') if x.is_file()}
    if actual!=EXPECTED: print(f'FAIL: expected {sorted(EXPECTED)}, found {sorted(actual)}',file=sys.stderr); return 2
    failures=[]; dependencies={}
    for name in sorted(EXPECTED):
        issues,needed=inspect(a.directory/name,a.readelf); failures.extend(f'{name}: {x}' for x in issues); dependencies[name]=needed
    for name,needed in dependencies.items():
        unknown=sorted(x for x in needed if x not in EXPECTED and x not in SYSTEM)
        if unknown: failures.append(f'{name}: unresolved DT_NEEDED: {", ".join(unknown)}')
    if 'libSDL2.so' not in dependencies['libmain.so']: failures.append('libmain.so does not depend on bundled libSDL2.so')
    main_blob=(a.directory/'libmain.so').read_bytes(); sdl_blob=(a.directory/'libSDL2.so').read_bytes()
    for token in (b'Java_com_oagin_outlast_OutlastActivity_nativeSetAssetManager',
                  b'Java_com_oagin_outlast_OutlastActivity_nativeInjectKey',
                  b'Java_com_oagin_outlast_OutlastActivity_nativeInjectMouseRel',
                  b'Java_com_oagin_outlast_OutlastActivity_nativeInjectMouseButton',b'SDL_main'):
        if token not in main_blob: failures.append('libmain.so missing entry token '+token.decode('ascii'))
    if b'com/oagin/outlast/sdl/SDLActivity' not in sdl_blob: failures.append('libSDL2.so missing relocated SDLActivity lookup')
    for token in LEGACY:
        if token in main_blob or token in sdl_blob: failures.append('legacy upstream JNI namespace in ELF: '+token.decode('ascii'))
    dynsym=run(a.readelf,'--dyn-syms','-W',str(a.directory/'libmain.so'))
    unresolved=[name for name in NETWORK if re.search(r'\bUND\b.*\b'+re.escape(name)+r'$',dynsym,re.M)]
    if unresolved: failures.append('libmain.so still imports host network syscalls: '+', '.join(unresolved))
    if failures:
        for f in failures: print('FAIL:',f,file=sys.stderr)
        return 1
    hashes={name:hashlib.sha256((a.directory/name).read_bytes()).hexdigest() for name in sorted(EXPECTED)}
    if a.manifest:
        m=json.loads(a.manifest.read_text(encoding='utf-8')); m['nativeBuildCompleted']=True; m['runtimeState']='native-bundle-verified'
        m['nativeBuildAbi']='arm64-v8a'; m['nativeBuildNdkVersion']='27.3.13750724'; m['native16kAligned']=True
        m['nativeLibrariesPackaged']=sorted(EXPECTED); m['nativeLibrarySha256']=hashes
        m['oaginNetworkPolicyCompiledOut']=True
        a.manifest.write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
    print('PASS: Outlast ARM64 inventory, JNI namespace, offline HLE imports and 16 KB ELF/RELRO checks.')
    for name,digest in hashes.items(): print(f'{digest}  {name}')
    return 0

if __name__=='__main__': raise SystemExit(main())
