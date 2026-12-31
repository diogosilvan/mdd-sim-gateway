#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Packs the VoWiFi component for the TP-Link NX620v (Linux ARM64).

The same commit and binaries always give the same bytes. The package carries the licenses of
everything linked into the programs and says where the exact source is.

usage: package-nx620v.py VERSION BIN_DIR CODEC_SRC_DIR GO OUTPUT.tar.gz
BIN_DIR holds mdd-vowifi, mdd-aka-at, mdd-sip and mdd-volte. CODEC_SRC_DIR holds the unpacked
opencore-amr-* and vo-amrwbenc-* sources. GOMODCACHE must be set.
"""
import glob
import gzip
import hashlib
import io
import os
import re
import struct
import subprocess
import sys
import tarfile

PROGRAMS = ("mdd-vowifi", "mdd-aka-at", "mdd-sip", "mdd-volte")
REPOSITORY = "https://github.com/diogosilvan/mdd-sim-gateway"
LICENSE = re.compile(r"^(licen[cs]e|copying|notice|patents)([._-].*)?$", re.I)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def license_files(folder):
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if LICENSE.match(n)]


def module_dir(cache, path, version):
    escaped = re.sub(r"[A-Z]", lambda m: "!" + m[0].lower(), path)
    return os.path.join(cache, *f"{escaped}@{version}".split("/"))


def main():
    version, bins, codecs, go, output = sys.argv[1:]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    git = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain"):
        sys.exit("commit first: the package names the commit it was built from")
    commit, cache = git("rev-parse", "HEAD"), os.environ["GOMODCACHE"]

    files, modules, go_version = {}, {}, ""
    for name in PROGRAMS:
        data = read(os.path.join(bins, name))
        if data[:5] != b"\x7fELF\x02" or struct.unpack("<H", data[18:20])[0] != 183:
            sys.exit(f"{name} is not a 64-bit ARM Linux program")
        files[name] = (data, 0o755)
        info = subprocess.run([go, "version", "-m", os.path.join(bins, name)], check=True, capture_output=True, text=True).stdout
        go_version = re.search(r": (go\S+)", info)[1]
        for line in info.splitlines():
            f = line.split("\t")
            if len(f) > 3 and f[1] == "dep":
                last = f
                modules[f[2]] = f[3]
            elif len(f) > 3 and f[1] == "=>":  # replaced by a copy inside this repository, or by another module
                modules.pop(last[2])
                if not f[2].startswith("."):
                    modules[f[2]] = f[3]

    notices = [("Go standard library " + go_version, license_files(os.path.join(os.environ["GOROOT"])))]
    for path, ver in sorted(modules.items()):
        notices.append((f"{path} {ver}", license_files(module_dir(cache, path, ver))))
    for pattern in ("opencore-amr-*", "vo-amrwbenc-*"):
        folder = [d for d in glob.glob(os.path.join(codecs, pattern)) if os.path.isdir(d)][0]
        notices.append((os.path.basename(folder), license_files(folder)))
    text = io.StringIO()
    for title, paths in notices:
        if not paths:
            sys.exit("no license text found for " + title)
        for p in paths:
            text.write(f"\n===== {title}: {os.path.basename(p)} =====\n\n{read(p).decode('utf8', 'replace').replace(chr(13), '')}\n")
    files["THIRD_PARTY_LICENSES.txt"] = (text.getvalue().encode(), 0o644)
    files["LICENSE-GPL-3.0.txt"] = (read(os.path.join(root, "LICENSE")), 0o644)
    files["LICENSE-AGPL-3.0.txt"] = (read(os.path.join(root, "providers/vowifi-go/upstream/vowifi-go/LICENSE")), 0o644)
    files["NOTICE.txt"] = (read(os.path.join(root, "NOTICE")), 0o644)
    files["SOURCE.txt"] = (f"""VoWiFi component for the TP-Link NX620v, version {version}

These programs are free software, without any warranty. mdd-vowifi, mdd-aka-at, mdd-sip and mdd-volte are
under the GNU AGPL 3.0; parts shared with the rest of the project are under the GNU GPL 3.0.

Complete source of this version: {REPOSITORY}/tree/{commit}
AMR codecs: opencore-amr 0.1.6 and vo-amrwbenc 0.1.3, from https://sourceforge.net/projects/opencore-amr/
Built with {go_version}, CGO_ENABLED=1 for mdd-vowifi and 0 for the others.

If you change these programs and let others use them over a network, the AGPL requires you to
offer them the source of your version.
""".encode(), 0o644)

    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, (data, mode) in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(data), mode
            tar.addfile(entry, io.BytesIO(data))
    packed = gzip.compress(raw.getvalue(), 9, mtime=0)
    with open(output, "wb") as f:
        f.write(packed)
    print(f"{hashlib.sha256(packed).hexdigest()}  {os.path.basename(output)}  {len(packed)} bytes, {len(modules)} Go modules")


if __name__ == "__main__":
    main()
