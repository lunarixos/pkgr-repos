#!/usr/bin/env python3
"""Package a staged Lunarix desktop tree. Run with PKGR TREE OUTPUT."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

pkgr, tree, output = map(Path, sys.argv[1:])
pkgr = pkgr.resolve()
tree = tree.resolve()
output = output.resolve()
output.mkdir(parents=True, exist_ok=True)
desktop = tree / 'usr/lib/lunarix/desktop'
libs = desktop / 'lib'
runtime = tree / 'usr/lib/lunarix/runtime'
versions = dict(line.split() for line in (tree / 'usr/share/lunarix-desktop/arch-versions').read_text().splitlines())
font_version, font_revision = versions['adwaita-fonts'].rsplit('-', 1)
packages = {
    'glibc': (versions['glibc'] + '.1', 'GNU C runtime and loader for Lunarix packages'),
    'desktop-libs': ('1-2', 'Shared desktop support libraries'),
    'wayland': ('1-1', 'Wayland client and server libraries'),
    'libxkbcommon': ('1-1', 'Keyboard mapping library and layouts'),
    'libinput': ('1-1', 'Input device library and quirks'),
    'fonts': (f'{font_version}-{int(font_revision) + 1}', 'Adwaita Mono and font configuration'),
    'mesa': (versions['mesa'].split(':')[-1], 'Mesa graphics libraries and drivers'),
    'wlroots': ('0.20.2-1', 'Wayland compositor libraries'),
    'seatd': (versions['seatd'], 'Seat management daemon'),
    'foot': ('1.28.0-2', 'Wayland terminal'),
    # The old placeholder was version 1-1. Keep a higher package revision.
    'mangowm': ('2.0.19.14-2', 'MangoWC 0.19.14 compositor and session tools'),
    'mango-desktop': ('0.19.14-1', 'MangoWC session with Foot'),
}
depends = defaultdict(set)
depends['mango-desktop'].update(['mangowm>=2.0.19.14-1', 'foot>=1.28.0-2'])
depends['mangowm'].update(['seatd', 'udev', 'mesa', 'fonts', 'lunarix-base>=0.5.0-12', 'pkgr>=0.6.5'])
depends['foot'].add('fonts')
config = {'fonts': 'etc/fonts/fonts.conf', 'foot': 'etc/xdg/foot/foot.ini', 'mangowm': 'etc/mango/config.conf'}
owners = {}
def assign(name, *patterns):
    for pattern in patterns:
        matches = list(tree.glob(pattern))
        if not matches:
            raise ValueError(f'missing desktop input: {pattern}')
        for path in matches:
            for item in [path] if path.is_symlink() or path.is_file() else path.rglob('*'):
                if item.is_symlink() or item.is_file():
                    if item in owners:
                        raise ValueError(f'duplicate owner: {item}')
                    owners[item] = name

assign('glibc', 'usr/lib/lunarix/runtime', 'usr/share/licenses/lunarix-runtime', 'usr/lib/lunarix/desktop/run')
assign('fonts', 'usr/share/fonts', 'usr/share/lunarix-desktop/fonts.conf')
assign('libxkbcommon', 'usr/share/xkeyboard-config-2', 'usr/share/X11')
assign('libinput', 'usr/share/libinput')
assign('foot', 'usr/bin/foot', 'etc/xdg/foot', 'usr/share/terminfo')
assign('mangowm', 'usr/bin/mango*', 'usr/bin/mmsg', 'usr/sbin/lunarix-desktop-start', 'etc/mango')
assign('desktop-libs', 'usr/share/lunarix-desktop/arch-*')
assign('mesa', 'usr/lib/lunarix/desktop/dri', 'usr/lib/lunarix/desktop/gbm', 'usr/lib/lunarix/desktop/50_mesa.json')
for name, programs in {'foot':['foot'], 'mangowm':['mango','mmsg','mangonag'], 'seatd':['seatd']}.items():
    for program in programs:
        assign(name, 'usr/lib/lunarix/desktop/bin/' + program)
for name, patterns in {
    'wayland':['wayland-*'], 'libinput':['input'], 'libxkbcommon':['xkbcommon'],
    'wlroots':['wlroots-*'],
    'mesa':['EGL*','GLES*','gbm','gallium-*'],
}.items():
    for pattern in patterns:
        assign(name, 'usr/lib/lunarix/desktop/lib/lib' + pattern + '.so*')
for path in (tree / 'usr/share/licenses/mango-desktop').iterdir():
    owner = {'adwaita-fonts':'fonts', 'mango':'mangowm', 'scenefx':'mangowm',
             'wlroots0.20':'wlroots', 'xkeyboard-config':'libxkbcommon', 'fcft':'foot',
             'libutf8proc':'foot', 'libliftoff':'wlroots'}.get(path.name, path.name)
    assign(owner if owner in packages else 'wlroots', str(path.relative_to(tree)))

external_libraries = {libs / 'libudev.so.1': 'udev'}

# Follow DT_NEEDED until another named component owns the dependency.
needed = {}
for folder in ('bin', 'lib', 'gbm', 'dri'):
    for path in (desktop / folder).iterdir():
        if path.is_symlink():
            continue
        dynamic = subprocess.check_output(['readelf','-d',path], text=True, env=dict(os.environ, LC_ALL='C'))
        needed[path] = []
        for soname in re.findall(r'\(NEEDED\).*?\[(.*?)\]', dynamic):
            dep = libs / soname
            if not dep.exists() and dep not in external_libraries:
                dep = runtime / soname
            if not dep.exists() and dep not in external_libraries:
                raise ValueError(f'{path} needs missing {soname}')
            needed[path].append(dep)
users = defaultdict(set)
def visit(path, name):
    for dep in needed.get(path, []):
        if dep in owners or dep in external_libraries or name in users[dep]:
            continue
        users[dep].add(name)
        visit(dep, name)
for path, name in owners.items():
    visit(path, name)
for path, names in users.items():
    owners[path] = next(iter(names)) if len(names) == 1 else 'desktop-libs'
library_owners = owners | external_libraries
for path, links in needed.items():
    name = owners[path]
    depends[name].add('glibc')
    depends[name].update(library_owners[dep] for dep in links if library_owners[dep] != name)
for path in tree.rglob('*'):
    if (path.is_file() or path.is_symlink()) and path not in owners and path != tree / '.PKGRINFO':
        raise ValueError(f'unassigned file: {path}')

with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    for path, name in owners.items():
        dest = work / name / path.relative_to(tree)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest, follow_symlinks=False)
    legacy_fonts = work / 'fonts/usr/share/lunarix-desktop/fonts.conf'
    system_fonts = work / 'fonts/etc/fonts/fonts.conf'
    system_fonts.parent.mkdir(parents=True, exist_ok=True)
    system_fonts.write_text(legacy_fonts.read_text().replace('</fontconfig>',
        '  <include ignore_missing="yes">/etc/fonts/conf.d</include>\n'
        '  <include ignore_missing="yes" prefix="xdg">fontconfig/fonts.conf</include>\n'
        '</fontconfig>'))
    legacy_fonts.unlink()
    legacy_fonts.symlink_to('../../../etc/fonts/fonts.conf')
    desktop_doc = work / 'desktop-libs/usr/share/doc/desktop-libs'
    desktop_doc.mkdir(parents=True, exist_ok=True)
    for metadata in (work / 'desktop-libs/usr/share/lunarix-desktop').glob('arch-*'):
        metadata.rename(desktop_doc / metadata.name)
    launcher = work / 'seatd/usr/bin/seatd'
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text('#!/bin/sh\nexec /usr/lib/lunarix/desktop/run seatd "$@"\n')
    launcher.chmod(0o755)
    doc = work / 'mango-desktop/usr/share/doc/mango-desktop/session'
    doc.parent.mkdir(parents=True)
    doc.write_text('From your regular login on the graphical console, run mango -s foot.\n')
    for name, (version, description) in packages.items():
        fields = [f'name={name}', f'version={version}', 'arch=x86_64', f'description={description}']
        fields.extend('depend=' + dep for dep in sorted(depends[name]))
        if name in config:
            fields.append('config=' + config[name])
        manifest = work / 'package.info'
        manifest.write_text('\n'.join(fields) + '\n')
        print(name, sorted(depends[name]), flush=True)
        subprocess.run([pkgr, 'pack', manifest, work / name], cwd=output, check=True)
