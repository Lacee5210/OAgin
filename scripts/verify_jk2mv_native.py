#!/usr/bin/env python3
"""Verify JK2MV outputs are AArch64 ELF with 16 KiB PT_LOAD alignment."""
from __future__ import annotations
import argparse,hashlib,pathlib,struct,sys,zipfile
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for chunk in iter(lambda:f.read(1048576),b""): h.update(chunk)
 return h.hexdigest()
def elf(p):
 d=p.read_bytes()
 if len(d)<64 or d[:4]!=b"\x7fELF" or d[4]!=2 or d[5]!=1: raise RuntimeError(f"{p.name}: invalid ELF64 LE")
 machine=struct.unpack_from("<H",d,18)[0]
 if machine!=183: raise RuntimeError(f"{p.name}: expected AArch64, got {machine}")
 phoff=struct.unpack_from("<Q",d,32)[0]; entsize,n=struct.unpack_from("<HH",d,54)
 if entsize<56 or n==0 or phoff+entsize*n>len(d): raise RuntimeError(f"{p.name}: invalid program headers")
 align=[]
 for i in range(n):
  o=phoff+i*entsize
  if struct.unpack_from("<I",d,o)[0]!=1: continue
  po=struct.unpack_from("<Q",d,o+8)[0]; va=struct.unpack_from("<Q",d,o+16)[0]; al=struct.unpack_from("<Q",d,o+48)[0]
  if al<16384 or (va-po)%16384: raise RuntimeError(f"{p.name}: PT_LOAD[{i}] is not 16 KiB aligned")
  align.append(al)
 if not align: raise RuntimeError(f"{p.name}: no PT_LOAD segments")
 print(f"PASS ELF {p.name}: AArch64, {len(align)} PT_LOAD, min p_align=0x{min(align):x}")
def main():
 a=argparse.ArgumentParser()
 a.add_argument("--engine",required=True,type=pathlib.Path); a.add_argument("--menu",required=True,type=pathlib.Path)
 a.add_argument("--assets",required=True,type=pathlib.Path); a.add_argument("--ndk",type=pathlib.Path); a.add_argument("--host-tag",default="")
 x=a.parse_args()
 try:
  for p in (x.engine,x.menu,x.assets):
   if not p.is_file() or not p.stat().st_size: raise RuntimeError(f"Missing/empty output: {p}")
  elf(x.engine); elf(x.menu)
  with zipfile.ZipFile(x.assets) as z:
   bad=z.testzip()
   if bad: raise RuntimeError(f"assetsmv.pk3 CRC failure: {bad}")
   names=z.namelist()
   if not names or len(names)!=len(set(names)): raise RuntimeError("assetsmv.pk3 empty or has duplicate entries")
  print(f"PASS PK3 {x.assets.name}: valid ZIP archive, {len(names)} entries")
  for p in (x.engine,x.menu,x.assets): print(f"SHA256 {p.name} {sha(p)}")
 except Exception as e: print(f"FAIL: {e}",file=sys.stderr); return 2
 return 0
if __name__=="__main__": raise SystemExit(main())
