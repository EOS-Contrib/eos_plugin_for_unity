#!/usr/bin/env python3
"""
Migrate a Unity project that uses the EOS Plugin for Unity to the renamed packages and namespaces:

    namespaces  PlayEveryWare.*         -> Epic.OnlineServices.UnityPlugin.*
    packages    com.playeveryware.eos*  -> com.epicgames.eos.unityplugin*

Run it on a consumer Unity project, with the Unity Editor CLOSED, AFTER you have replaced the
com.playeveryware.eos* packages with the com.epicgames.eos.unityplugin* ones (Package Manager or
manifest.json). It stops without changing anything if the new package is not installed yet, or if an old
com.playeveryware.eos* dependency is still listed.
Works on Windows, macOS and Linux (Python 3.8+, standard library only). It changes:

  1. Packages/manifest.json  - leftover old package names, such as in "testables" or a scoped-registry
                               scope. Dependencies are not touched.
  2. Packages/packages-lock.json - deleted if it still lists old packages, so Unity regenerates it.
  3. Text assets under Assets/ and in your own embedded packages in Packages/:
       - C# namespaces / type names
           PlayEveryWare.EpicOnlineServices -> Epic.OnlineServices.UnityPlugin
           PlayEveryWare.Common             -> Epic.OnlineServices.UnityPlugin.Common
         (.cs, .unity, .prefab, .asset and other YAML assets, link.xml)
       - short relative references 'EpicOnlineServices.X' / 'using EpicOnlineServices;' inside
         'namespace PlayEveryWare.*' code (e.g. imported samples) -> Epic.OnlineServices.UnityPlugin
       - package / assembly / Android package names
           com.playeveryware.eos-<platform>      -> com.epicgames.eos.unityplugin.<platform>
                                                   (gdk, ps4, ps5, switch, switch2)
           com.playeveryware.eos[.x|-x]          -> com.epicgames.eos.unityplugin[.x|-x]
           com.playeveryware.platformspecific-x  -> com.epicgames.eos.unityplugin.platformspecific-x
           com.playeveryware.googlelogin         -> com.epicgames.eos.unityplugin.googlelogin
           com.pew.eos_dependencies              -> com.epicgames.eos.unityplugin.eos_dependencies
         (asmdef/asmref references by name, InternalsVisibleTo, UnityEvent assembly names, link.xml, .java/.kt,
          Android library manifest / build.gradle namespace)
       - http(s) URLs are left unchanged.
  4. File names under Assets/ with the old package/assembly names (e.g. imported sample asmdefs), with their
     .meta. GUIDs are not changed.
  5. .json files under Assets/, your own embedded packages and ProjectSettings/Packages/ (e.g. the code
     coverage assembly list): package / assembly names only.

It does NOT touch ProjectSettings/ProjectSettings.asset (your company name / bundle IDs), Library/, Temp/,
Logs/, obj/, the plugin's own packages, or anything outside Assets/, Packages/ and ProjectSettings/Packages/.

A backup of every file it changes or deletes is written to <Project>/RenameMigrationBackup_<timestamp>/
(outside Assets/, so Unity ignores it). Running it again on a migrated project changes nothing.

Usage (copy this file into the project root, next to Assets/ and Packages/):
    python migrate_project_to_new_package_name.py              # preview, confirm, apply
    python migrate_project_to_new_package_name.py --dry-run    # preview only
    python migrate_project_to_new_package_name.py --project-path /path/to/MyGame --yes
"""

import argparse
import datetime
import json
import os
import re
import shutil
import sys

# ------------------------------------------------------------------ names
NEW_NAMESPACE = 'Epic.OnlineServices.UnityPlugin'
NEW_PACKAGE = 'com.epicgames.eos.unityplugin'
NEW_META_KEY = 'com_epicgames_eos_unityplugin'
OLD_ANDROID_LIB = 'com.pew.eos_dependencies'
NEW_ANDROID_LIB = 'com.epicgames.eos.unityplugin.eos_dependencies'
OLD = 'playeveryware'
OLD_PKG = r'com\.' + OLD + r'\.eos(?![A-Za-z0-9])'
# Restricted platform packages: com.playeveryware.eos-<platform> -> com.epicgames.eos.unityplugin.<platform>
PLATFORMS = ('gdk', 'ps4', 'ps5', 'switch2', 'switch')
OLD_PLATFORM_PKG = r'com\.' + OLD + r'\.eos-(' + '|'.join(PLATFORMS) + r')(?![A-Za-z0-9_])'

DEFAULT_TEXT_EXTENSIONS = ['.cs', '.asmdef', '.asmref', '.unity', '.prefab', '.asset', '.xml',
                           '.controller', '.overrideController', '.playable', '.signal', '.mixer',
                           '.java', '.kt',   # Android plugin sources (e.g. the Google sign-in sample)
                           '.gradle']        # Android library namespace (eos_dependencies.androidlib)

A = re.ASCII
RE_IN_PEW_NAMESPACE = re.compile(r'^\s*namespace\s+PlayEveryWare\b', re.MULTILINE | A)
RE_RELATIVE = re.compile(r'(?<![\w.])EpicOnlineServices(?=\s*[.;])', A)
RE_NAMESPACE = re.compile(r'(?<!com\.)\bPlayEveryWare\.(EpicOnlineServices|Common)\b', A)
RE_NAMES = re.compile(r'''(https?://[^\s)"'>\]]*)'''
                      r'|' + OLD_PLATFORM_PKG +
                      r'|' + OLD_PKG +
                      r'|com\.' + OLD + r'\.(platformspecific|googlelogin)\b'
                      r'|com_' + OLD + r'\b'
                      r'|com\.pew\.eos_dependencies\b', A)
RE_QUICK = re.compile(OLD + r'|com\.pew\.eos_dependencies', re.IGNORECASE)
RE_LEFTOVER = re.compile(OLD + r'|com\.pew\.eos_dependencies', re.IGNORECASE)
RE_MANIFEST_KEY = re.compile(r'"com\.' + OLD + r'\.eos((?:-[A-Za-z0-9_]+)?)"', A)
RE_OLD_DEPENDENCY = re.compile(r'^com\.' + OLD + r'\.eos(?![A-Za-z0-9])', A)


def convert_name(name):
    name = re.sub(r'^' + OLD_PLATFORM_PKG, NEW_PACKAGE + r'.\1', name)
    name = re.sub(r'^' + OLD_PKG, NEW_PACKAGE, name)
    name = re.sub(r'^com\.' + OLD + r'\.platformspecific', NEW_PACKAGE + '.platformspecific', name)
    return name


def convert_text(text, namespaces=True):
    """Return (new_text, namespace_count, name_count). With namespaces=False only package/assembly
    names are renamed (used for .json files)."""
    counts = {'ns': 0, 'names': 0}

    def relative(_m):
        counts['ns'] += 1
        return NEW_NAMESPACE

    def namespace(m):
        counts['ns'] += 1
        return NEW_NAMESPACE if m.group(1) == 'EpicOnlineServices' else NEW_NAMESPACE + '.Common'

    def names(m):
        if m.group(1):
            return m.group(0)            # keep URLs
        counts['names'] += 1
        if m.group(2) or m.group(3):          # platform package, or platformspecific/googlelogin
            return NEW_PACKAGE + '.' + (m.group(2) or m.group(3))
        if m.group(0) == OLD_ANDROID_LIB:
            return NEW_ANDROID_LIB
        if m.group(0).startswith('com_'):
            return NEW_META_KEY
        return NEW_PACKAGE

    # Code inside 'namespace PlayEveryWare.*' (e.g. imported samples) can use the short relative form
    # 'EpicOnlineServices.X' / 'using EpicOnlineServices;'. That segment no longer exists in the new
    # structure, so write the full name. Only done in files that declare a PlayEveryWare namespace.
    if namespaces:
        if RE_IN_PEW_NAMESPACE.search(text):
            text = RE_RELATIVE.sub(relative, text)
        text = RE_NAMESPACE.sub(namespace, text)
    text = RE_NAMES.sub(names, text)
    return text, counts['ns'], counts['names']


# ------------------------------------------------------------------ file helpers
def L(path):
    """Path for OS calls. On Windows, use the extended-length form so paths over 260 characters
    (deep Assets/Samples folders, backup copies) work without the system-wide long-path setting."""
    if os.name != 'nt':
        return path
    path = os.path.abspath(path)
    if path.startswith('\\\\?\\'):
        return path
    if path.startswith('\\\\'):
        return '\\\\?\\UNC\\' + path[2:]
    return '\\\\?\\' + path


def read_text(path):
    # ISO-8859-1 is a byte-preserving round trip: keeps BOMs, CRLF/LF and encodings.
    with open(L(path), 'rb') as f:
        return f.read().decode('latin-1')


def write_text(path, text):
    with open(L(path), 'wb') as f:
        f.write(text.encode('latin-1'))


def walk_files(root):
    prefix_len = len(L(root)) - len(root)
    for dirpath, _dirnames, filenames in os.walk(L(root)):
        for name in filenames:
            yield os.path.join(dirpath, name)[prefix_len:]


class Migration:
    def __init__(self, root, text_extensions, dry_run):
        self.root = root
        self.text_extensions = set(text_extensions)
        self.dry_run = dry_run
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        self.backup_root = os.path.join(root, 'RenameMigrationBackup_' + stamp)
        self.changes = []
        self.warnings = []
        self.notes = []
        self.leftovers = []

    def rel(self, path):
        return os.path.relpath(path, self.root).replace('\\', '/')

    def backup(self, path):
        if self.dry_run:
            return
        dest = os.path.join(self.backup_root, self.rel(path))
        if os.path.exists(L(dest)):
            return                       # keep the first (original) copy
        os.makedirs(L(os.path.dirname(dest)), exist_ok=True)
        shutil.copy2(L(path), L(dest))

    def write(self, path, text):
        if not self.dry_run:
            write_text(path, text)

    # -------------------------------------------------------------- 1. manifest.json
    def migrate_manifest(self):
        # Dependencies were checked by check_package_installed(); only "testables" entries and
        # scoped-registry scopes can still carry the old package names here.
        manifest = os.path.join(self.root, 'Packages', 'manifest.json')
        text = read_text(manifest)
        renamed = []

        def key(m):
            suffix = m.group(1)                  # '' or '-<suffix>'
            name = NEW_PACKAGE + ('.' + suffix[1:] if suffix[1:] in PLATFORMS else suffix)
            renamed.append(name)
            return '"' + name + '"'

        new = RE_MANIFEST_KEY.sub(key, text)
        if new != text:
            self.backup(manifest)
            self.write(manifest, new)
            self.changes.append(('Packages/manifest.json', 'renamed: ' + ', '.join(sorted(set(renamed)))))

    # -------------------------------------------------------------- 2. packages-lock.json
    def migrate_lock(self):
        lock = os.path.join(self.root, 'Packages', 'packages-lock.json')
        if os.path.isfile(L(lock)) and 'com.playeveryware' in read_text(lock):
            self.backup(lock)
            if not self.dry_run:
                os.remove(L(lock))
            self.changes.append(('Packages/packages-lock.json', 'deleted (Unity regenerates it)'))

    # -------------------------------------------------------------- 3-5
    def scan_roots(self):
        # Assets/, your own embedded packages in Packages/ and ProjectSettings/Packages/. The plugin's own
        # packages are never changed (old copies were rejected by check_package_installed());
        # Packages/manifest.json has its own step.
        roots = [os.path.join(self.root, 'Assets')]
        for name, folder in sorted(embedded_packages(self.root).items(), key=lambda kv: kv[1]):
            if name.startswith(NEW_PACKAGE):
                self.notes.append('Packages/%s (%s): the plugin package itself, not changed.' % (folder, name))
            else:
                roots.append(os.path.join(self.root, 'Packages', folder))
        ps_packages = os.path.join(self.root, 'ProjectSettings', 'Packages')
        if os.path.isdir(L(ps_packages)):
            roots.append(ps_packages)
        return roots

    def check_package_json(self, path, text):
        # A dependency on the old package in your own package.json is renamed but keeps its old version.
        try:
            dependencies = json.loads(text).get('dependencies', {})
        except ValueError:
            return
        for name, version in dependencies.items():
            major = re.match(r'(\d+)\.', version) if isinstance(version, str) else None
            if name.startswith(NEW_PACKAGE) and major and int(major.group(1)) < 7:
                self.warnings.append('%s depends on %s %s. Update that version to 7.0.0 or later.'
                                     % (self.rel(path), name, version))

    def migrate_text_assets(self, roots):
        for root in roots:
            for path in walk_files(root):
                ext = os.path.splitext(path)[1]
                is_json = ext == '.json'
                if ext not in self.text_extensions and not is_json:
                    continue
                text = read_text(path)
                if not RE_QUICK.search(text):
                    continue
                new, ns, names = convert_text(text, namespaces=not is_json)
                if new != text:
                    self.backup(path)
                    self.write(path, new)
                    self.changes.append((self.rel(path), 'namespace refs: %d, package/assembly names: %d' % (ns, names)))
                    if os.path.basename(path) == 'package.json':
                        self.check_package_json(path, new)

    def migrate_file_names(self):
        assets = os.path.join(self.root, 'Assets')
        for path in sorted(walk_files(assets)):
            name = os.path.basename(path)
            if name.endswith('.meta'):
                continue
            new_name = convert_name(name)
            if new_name == name:
                continue
            new_path = os.path.join(os.path.dirname(path), new_name)
            if os.path.exists(L(new_path)):
                self.warnings.append('%s already exists; %s not renamed.' % (self.rel(new_path), self.rel(path)))
                continue
            self.backup(path)
            if not self.dry_run:
                os.rename(L(path), L(new_path))
                if os.path.exists(L(path + '.meta')):
                    os.rename(L(path + '.meta'), L(new_path + '.meta'))
            self.changes.append((self.rel(path), 'renamed to %s (+ .meta, GUID kept)' % new_name))

    def find_leftovers(self, roots):
        if self.dry_run:
            return
        exts = self.text_extensions | {'.json', '.txt', '.md'}
        for root in roots:
            for path in walk_files(root):
                if os.path.splitext(path)[1] not in exts:
                    continue
                for number, line in enumerate(read_text(path).splitlines(), 1):
                    if RE_LEFTOVER.search(line):
                        self.leftovers.append('%s:%d: %s' % (self.rel(path), number, line.strip()))
                        break

    def run(self):
        self.migrate_manifest()
        self.migrate_lock()
        roots = self.scan_roots()
        self.migrate_text_assets(roots)
        self.migrate_file_names()
        self.find_leftovers(roots)
        self.report()

    def report(self):
        mode = 'DRY RUN (nothing written)' if self.dry_run else 'APPLIED'
        print('\n=== EOS plugin rename migration: %s ===' % mode)
        print('Project: %s' % self.root)
        print('Target:  %s* / %s.*' % (NEW_PACKAGE, NEW_NAMESPACE))
        if not self.dry_run and self.changes:
            print('Backup:  %s' % self.backup_root)
        print('\n--- Changes (%d) ---' % len(self.changes))
        width = max([len(f) for f, _ in self.changes] + [4])
        for f, change in self.changes:
            print('%s  %s' % (f.ljust(width), change))
        if self.notes:
            print('\n--- Not changed ---')
            for n in self.notes:
                print('  ' + n)
        if self.warnings:
            print('\n--- Warnings ---')
            for w in self.warnings:
                print('  ! ' + w)
        if self.leftovers:
            print('\n--- Remaining old names (review by hand; comments, URLs and display text are expected) ---')
            for line in self.leftovers[:50]:
                print('  ' + line)
            if len(self.leftovers) > 50:
                print('  ... and %d more' % (len(self.leftovers) - 50))
        print('''
--- Next steps ---
  1. Open the project in Unity and let it resolve packages (it recreates packages-lock.json).
  2. Fix any remaining compile errors; check scenes/prefabs for 'Missing' UnityEvent targets.
  3. Test your application to confirm it works as expected.
  4. Commit the result, or restore from the backup folder if needed.''')


def embedded_packages(root):
    """Names of the packages embedded in Packages/ (any folder with a package.json, like Unity: folders
    ending in '~' or starting with '.' are ignored), mapped to their folder."""
    found = {}
    packages = os.path.join(root, 'Packages')
    for folder in sorted(os.listdir(L(packages))):
        if folder.startswith('.') or folder.endswith('~'):
            continue
        package_json = os.path.join(packages, folder, 'package.json')
        if not os.path.isfile(L(package_json)):
            continue
        try:
            with open(L(package_json), encoding='utf-8-sig') as f:
                name = json.load(f).get('name')
        except ValueError:
            continue
        if isinstance(name, str):
            found[name] = folder
    return found


def check_package_installed(root):
    """Stop before any change unless the new package replaced the old one in Packages/manifest.json."""
    manifest = os.path.join(root, 'Packages', 'manifest.json')
    try:
        with open(L(manifest), encoding='utf-8-sig') as f:
            dependencies = json.load(f).get('dependencies', {})
    except ValueError as e:
        raise RuntimeError('Packages/manifest.json is not valid JSON (%s).' % e)
    install_first = ('Replace com.playeveryware.eos* with com.epicgames.eos.unityplugin* in Package Manager '
                     '(or Packages/manifest.json) first, then run this script again. Compile errors until '
                     'then are expected.')

    embedded = embedded_packages(root)

    old = sorted(name for name in dependencies if RE_OLD_DEPENDENCY.match(name))
    old += sorted('%s (Packages/%s)' % (name, folder) for name, folder in embedded.items()
                  if RE_OLD_DEPENDENCY.match(name))
    if old:
        raise RuntimeError('The old package(s) %s are still installed. %s' % (', '.join(old), install_first))

    if NEW_PACKAGE not in dependencies and NEW_PACKAGE not in embedded:
        raise RuntimeError('%s is not installed. %s' % (NEW_PACKAGE, install_first))


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(
        description='Migrate a Unity project from com.playeveryware.eos* / PlayEveryWare.* to '
                    'com.epicgames.eos.unityplugin* / Epic.OnlineServices.UnityPlugin.*')
    parser.add_argument('--project-path', default=script_dir,
                        help='Unity project root (default: the folder this script is in)')
    parser.add_argument('--extra-extension', action='append', default=[], metavar='.EXT',
                        help='also process files with this extension (repeatable)')
    parser.add_argument('--dry-run', action='store_true', help='only report what would change')
    parser.add_argument('--yes', action='store_true', help='apply without the preview + confirmation prompt')
    parser.add_argument('--force', action='store_true', help='run even if the project looks open in Unity')
    args = parser.parse_args()

    # Pause before closing when started without arguments (e.g. double-clicked).
    interactive = len(sys.argv) == 1

    def finish(code=0):
        if interactive:
            try:
                input('Press Enter to close')
            except EOFError:
                pass
        sys.exit(code)

    applying = False                     # set once files may be changed
    try:
        root = os.path.abspath(args.project_path).rstrip('\\/')
        if not os.path.isdir(os.path.join(root, 'Assets')) or \
                not os.path.isfile(os.path.join(root, 'Packages', 'manifest.json')):
            raise RuntimeError("'%s' doesn't look like a Unity project (Assets/ or Packages/manifest.json missing)." % root)
        if os.path.exists(os.path.join(root, 'Temp', 'UnityLockfile')) and not args.force:
            raise RuntimeError('The project looks open in Unity (Temp/UnityLockfile exists). '
                               'Close Unity first, or pass --force.')
        check_package_installed(root)

        options = dict(root=root, text_extensions=DEFAULT_TEXT_EXTENSIONS + args.extra_extension)

        if not args.dry_run and not args.yes:
            Migration(dry_run=True, **options).run()
            answer = input("\nApply these changes to '%s'? A backup is made first. (y/N) " % root)
            if answer.strip().lower() not in ('y', 'yes'):
                print('Cancelled. Nothing was changed.')
                finish(0)

        applying = not args.dry_run
        Migration(dry_run=args.dry_run, **options).run()
    except (RuntimeError, OSError) as e:
        where = ''
        if isinstance(e, OSError) and e.filename:
            where = ' (%s)' % str(e.filename).replace('\\\\?\\', '')
        print('\nERROR: %s%s' % (e, where), file=sys.stderr)
        if applying:
            print('Files changed before the error are backed up in the RenameMigrationBackup_* folder.', file=sys.stderr)
        finish(1)
    finish(0)


if __name__ == '__main__':
    main()
