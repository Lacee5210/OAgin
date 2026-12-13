import os
import subprocess
from pathlib import Path

def init_repo(path, branch=None):
    subprocess.run(['git', 'init', '-q', str(path)], check=True)
    subprocess.run(['git', '-C', str(path), 'config', 'user.email', 'test@example.com'], check=True)
    subprocess.run(['git', '-C', str(path), 'config', 'user.name', 'Test User'], check=True)
    if branch:
        subprocess.run(['git', '-C', str(path), 'checkout', '-b', branch], check=True)
    (path / 'README').touch()
    subprocess.run(['git', '-C', str(path), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(path), 'commit', '-q', '-m', 'Initial commit'], check=True)

def git(repo, *args):
    subprocess.run(['git', '-C', str(repo)] + list(args), check=True)

def make_test_elf(path, *libs):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x7fELF' + b'\x00' * 60)

def setup_test_project(temp):
    source = temp / 'source'
    source.mkdir()
    init_repo(source)

    submodule_sources = []
    for name in ['mainui', 'extras', 'nanogl', 'gl4es']:
        sub = temp / ('sub-' + name)
        init_repo(sub)
        submodule_sources.append((sub, {
            'mainui': '3rdparty/mainui',
            'extras': '3rdparty/extras/xash-extras',
            'nanogl': '3rdparty/nanogl',
            'gl4es': '3rdparty/gl4es/gl4es',
        }[name]))

    for sub, relative in submodule_sources:
        subprocess.run(['git', '-c', 'protocol.file.allow=always', '-C', str(source),
                        'submodule', 'add', '-q', str(sub), relative], check=True)

    sdl = source / '3rdparty/SDL'
    init_repo(sdl)
    git(sdl, 'tag', 'release-2.32.8')
    sdl_java = sdl / 'android-project/app/src/main/java/org/libsdl/app'
    sdl_java.mkdir(parents=True)
    (sdl_java / 'SDLActivity.java').write_text('package org.libsdl.app; class SDLActivity {}\n', encoding='utf-8')
    for index in range(7):
        (sdl_java / f'SDLFixture{index}.java').write_text(f'package org.libsdl.app; class SDLFixture{index}{{}}\n', encoding='utf-8')
    (sdl / 'LICENSE.txt').write_text('SDL license fixture\n', encoding='utf-8')

    hlsdk = source / '3rdparty/hlsdk-portable'
    init_repo(hlsdk, branch='mobile_hacks')

    git(source, 'add', '.gitmodules', 'android', 'scripts', 'wscript')
    git(source, 'commit', '-q', '-m', 'Xash Android fixture')

    native = temp / 'native'
    native.mkdir()
    make_test_elf(native / 'libXSH2.so')
    make_test_elf(native / 'libxash.so', 'libXSH2.so')
