#!/usr/bin/env python3
"""Run the clean ROM in 86Box on a scratch copy of the rein_1 VM (docs/86box-runs.md).

    rein86.py prepare            ROM tree + scratch VM in build/86box/, then check
    rein86.py check              no video ROM but the clean ROM in any path 86Box searches
    rein86.py start              check, then launch 86Box held, automation on a UNIX socket
    rein86.py cmd <request...>   send one automation request, print the JSON reply
    rein86.py type <text>        type text on the US keyboard; \\n is Enter
    rein86.py verify             ROM at C0000h == first 32 KB of the clean ROM
    rein86.py disk ls [dir]      list a directory on C: of the scratch VM (a snapshot)
    rein86.py disk get <file>... copy files from C: of the scratch VM to the current dir
    rein86.py tools              build reinvga/tools, copy the programs to C:\\TOOLS (86Box stopped)

Environment: BOX86 (the 86Box binary), REIN_VM (the VM to copy), REIN_ROM (the ROM),
REIN_TOOLS (the tools repository).
"""
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BIOS = Path(__file__).resolve().parents[3]
BOX86 = Path(os.environ.get("BOX86", "/home/perhenden/devel/86Box/src/86Box"))
VM = Path(os.environ.get("REIN_VM",
                         Path.home() / ".local/share/86Box/Virtual Machines/rein_1"))
ROM = Path(os.environ.get("REIN_ROM", BIOS / "build/86c764p.ROM"))
TOOLS = Path(os.environ.get("REIN_TOOLS", BIOS.parent / "tools"))
OUT = BIOS / "build/86box"
ROMS = OUT / "roms"
SCRATCH = OUT / "vm"
CFG = SCRATCH / "86box.cfg"
DISK = SCRATCH / "hdd.vhd"
SOCK = OUT / "automation.sock"
CARD_ROM = "video/s3/86c764x1.bin"  # the Phoenix Trio64's file name in 86Box

# Set-1 make codes on the US layout: (unshifted, shifted) characters per key.
KEYS = {0x02: "1!", 0x03: "2@", 0x04: "3#", 0x05: "4$", 0x06: "5%", 0x07: "6^", 0x08: "7&",
        0x09: "8*", 0x0A: "9(", 0x0B: "0)", 0x0C: "-_", 0x0D: "=+", 0x10: "qQ", 0x11: "wW",
        0x12: "eE", 0x13: "rR", 0x14: "tT", 0x15: "yY", 0x16: "uU", 0x17: "iI", 0x18: "oO",
        0x19: "pP", 0x1A: "[{", 0x1B: "]}", 0x1E: "aA", 0x1F: "sS", 0x20: "dD", 0x21: "fF",
        0x22: "gG", 0x23: "hH", 0x24: "jJ", 0x25: "kK", 0x26: "lL", 0x27: ";:", 0x28: "'\"",
        0x29: "`~", 0x2B: "\\|", 0x2C: "zZ", 0x2D: "xX", 0x2E: "cC", 0x2F: "vV", 0x30: "bB",
        0x31: "nN", 0x32: "mM", 0x33: ",<", 0x34: ".>", 0x35: "/?", 0x39: "  ", 0x1C: "\n\n"}
SHIFT = 0x2A


def die(msg):
    sys.exit(f"rein86: {msg}")


def rom_paths():
    """The ROM paths 86Box searches, in its order (docs/86box-runs.md "ROM paths")."""
    paths = [ROMS, SCRATCH / "roms", BOX86.resolve().parent / "roms"]
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    paths += [Path(d) / "86Box/roms" for d in [home] + dirs.split(":") if d]
    return paths


def video_dirs(path):
    """Every directory named video under path, following links."""
    return [Path(root) / d for root, dirs, _ in os.walk(path, followlinks=True)
            for d in dirs if d.lower() == "video"]


def check_rom_set():
    """Fail unless no ROM path 86Box searches, but the clean ROM's tree, has a video directory.

    Run before every command: the video ROMs must be missing from the ROM set (86BOX-HOST)."""
    exe_roms = BOX86.resolve().parent / "roms"
    bad = [] if exe_roms.is_dir() else [f"{exe_roms} missing: 86Box has no ROM set"]
    for p in rom_paths()[1:]:
        bad += [f"{d} ({sum(len(f) for _, _, f in os.walk(d, followlinks=True))} files)"
                for d in video_dirs(p)]
    if bad:
        die("86BOX-HOST not met, video ROMs in the ROM set:\n  " + "\n  ".join(bad))


def check():
    """Fail unless the clean ROM is the only video ROM 86Box can find (86BOX-HOST)."""
    check_rom_set()
    bad = []
    for d in video_dirs(ROMS):
        files = [(Path(r) / f).relative_to(ROMS).as_posix()
                 for r, _, fs in os.walk(d, followlinks=True) for f in fs]
        if files != [CARD_ROM]:
            bad.append(f"{d}: {files}")
    clean = ROMS / CARD_ROM
    if not clean.is_file():
        bad.append(f"{clean} missing (run prepare)")
    elif clean.read_bytes() != ROM.read_bytes():
        bad.append(f"{clean} differs from {ROM} (run prepare)")
    if bad:
        die("86BOX-HOST not met:\n  " + "\n  ".join(bad))
    print(f"check: no video ROMs in the ROM set ({(BOX86.resolve().parent / 'roms').resolve()});"
          " the clean ROM is the only video ROM in", ", ".join(map(str, rom_paths())))


def patch_cfg(text):
    """The scratch VM's config: our disk, the Trio64, no install media, no host clock."""
    drop = ("hdd_01_fn", "gfxcard", "time_sync", "fdd_01_fn", "fdd_01_image_history",
            "cdrom_01_image_path", "cdrom_01_image_history")
    add = {"[Machine]": "time_sync = disabled", "[Video]": "gfxcard = s3_trio64_pci",
           "[Hard disks]": f"hdd_01_fn = {DISK}"}
    out, sections = [], set()
    for line in text.splitlines():
        if line.split("=")[0].strip().startswith(drop):
            continue
        out.append(line)
        if line.strip() in add:
            sections.add(line.strip())
            out.append(add[line.strip()])
    for sec in add.keys() - sections:
        out += ["", sec, add[sec]]
    return "\n".join(out) + "\n"


def hdd_path(cfg_text):
    for line in cfg_text.splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "hdd_01_fn":
            return Path(v.strip())
    die("no hdd_01_fn in the VM's config")


def running():
    """True if 86Box answers on the socket; a stale socket file is removed."""
    if not SOCK.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(str(SOCK))
        return True
    except OSError:
        SOCK.unlink()
        return False


def prepare():
    if not ROM.is_file():
        die(f"{ROM} missing: make vbios-86c764")
    if running():
        die("86Box is running on the scratch VM: rein86.py cmd quit")
    shutil.rmtree(OUT, ignore_errors=True)
    (ROMS / CARD_ROM).parent.mkdir(parents=True)
    shutil.copyfile(ROM, ROMS / CARD_ROM)
    text = (VM / "86box.cfg").read_text()
    SCRATCH.mkdir()
    shutil.copyfile(hdd_path(text), DISK)
    if (VM / "nvr").is_dir():
        shutil.copytree(VM / "nvr", SCRATCH / "nvr")
    CFG.write_text(patch_cfg(text))
    print(f"prepare: {ROMS / CARD_ROM}, scratch VM {SCRATCH} (from {VM})")
    check()


def start():
    check()
    if running():
        die("86Box is already running on the scratch VM")
    log = OUT / "86box.log"
    args = [str(BOX86), "--automation", f"unix:{SOCK}", "--automation-hold",
            "--automation-seed", "1", "-R", str(ROMS), "-L", str(log), "-N", str(CFG)]
    subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(100):
        if SOCK.exists():
            print("start:", " ".join(args))
            return
        time.sleep(0.1)
    die(f"no socket after 10 s; see {log}")


def request(line):
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(str(SOCK))
        s.sendall(line.encode() + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(1 << 20)
            if not chunk:
                break
            buf += chunk
    return json.loads(buf)


def type_text(text):
    for ch in text.replace("\\n", "\n"):
        code = next((c for c, k in KEYS.items() if ch in k), None)
        if code is None:
            die(f"no key for {ch!r}")
        codes = [SHIFT, code] if ch == KEYS[code][1] and ch != KEYS[code][0] else [code]
        for line in (f"key down {' '.join(map(hex, codes))}",
                     f"key up {' '.join(map(hex, reversed(codes)))}"):
            r = request(line)
            if not r.get("ok"):
                die(f"{line}: {r}")


def verify():
    want = ROM.read_bytes()[:0x8000]
    r = request("memr 0xC0000 0x8000")
    if not r.get("ok"):
        die(f"memr: {r}")
    got = bytes.fromhex(r["data"])
    if got != want:
        n = next(i for i in range(len(want)) if got[i] != want[i])
        die(f"C0000h differs from the clean ROM at offset {n:#x}")
    print("verify: C0000h-C7FFFh is the clean ROM")


MTOOLS_ENV = dict(os.environ, MTOOLS_SKIP_CHECK="1")


def to_raw(vhd, raw):
    """The VHD as a raw image; returns the mtools image spec of its first partition."""
    subprocess.run(["qemu-img", "convert", "-f", "vpc", "-O", "raw", vhd, raw], check=True)
    mbr = Path(raw).open("rb").read(512)
    lba = struct.unpack_from("<I", mbr, 446 + 8)[0]
    return f"{raw}@@{lba * 512}"


def vhd_footer(data, geometry):
    """A VHD footer with the given CHS geometry bytes and its checksum recomputed."""
    f = bytearray(data)
    f[0x38:0x3C] = geometry
    f[0x40:0x44] = bytes(4)
    f[0x40:0x44] = struct.pack(">I", ~sum(f) & 0xFFFFFFFF)
    return bytes(f)


def to_vhd(raw, vhd, like):
    """A dynamic VHD of the raw image, with the geometry of `like` (qemu-img writes its own)."""
    subprocess.run(["qemu-img", "convert", "-f", "raw", "-O", "vpc",
                    "-o", "subformat=dynamic,force_size=on", raw, vhd], check=True)
    geometry = Path(like).read_bytes()[-512:][0x38:0x3C]
    with open(vhd, "r+b") as f:
        for off in (0, f.seek(-512, os.SEEK_END)):  # dynamic: footer copy at the start too
            f.seek(off)
            footer = vhd_footer(f.read(512), geometry)
            f.seek(off)
            f.write(footer)


def tools():
    """Build reinvga/tools and copy the programs to C:\\TOOLS on the scratch disk."""
    if running():
        die("86Box is running on the scratch VM: rein86.py cmd quit first")
    subprocess.run(["make", "-C", TOOLS, "tools"], check=True)
    files = sorted(f for f in (TOOLS / "build").iterdir()
                   if f.suffix.upper() in (".COM", ".EXE", ".BAT"))
    with tempfile.TemporaryDirectory() as t:
        raw, new = Path(t) / "disk.raw", Path(t) / "disk.vhd"
        img = to_raw(DISK, raw)
        subprocess.run(["mmd", "-D", "s", "-i", img, "::/TOOLS"], env=MTOOLS_ENV,
                       stderr=subprocess.DEVNULL)  # fails if it exists: fine
        subprocess.run(["mcopy", "-o", "-m", "-i", img] + [str(f) for f in files]
                       + ["::/TOOLS/"], env=MTOOLS_ENV, check=True)
        to_vhd(raw, new, DISK)
        shutil.copyfile(new, DISK)
    print(f"tools: {', '.join(f.name for f in files)} -> C:\\TOOLS", flush=True)
    disk(["ls", "/TOOLS"])


def disk(args):
    """Read from a snapshot of the scratch disk; 86Box may be writing to it."""
    with tempfile.TemporaryDirectory() as t:
        snap, raw = Path(t) / "snap.vhd", Path(t) / "snap.raw"
        shutil.copyfile(DISK, snap)
        img = to_raw(snap, raw)
        env = MTOOLS_ENV
        if args[0] == "ls":
            d = args[1] if len(args) > 1 else "/"
            subprocess.run(["mdir", "-i", img, "::" + d], env=env, check=True)
        elif args[0] == "get":
            subprocess.run(["mcopy", "-n", "-m", "-i", img] + ["::" + f for f in args[1:]]
                           + ["."], env=env, check=True)
        else:
            die("disk ls [dir] | disk get <file>...")


def main(argv):
    if not argv:
        die(__doc__)
    cmd, rest = argv[0], argv[1:]
    check_rom_set()  # always, before anything else
    if cmd == "prepare":
        prepare()
    elif cmd == "check":
        check()
    elif cmd == "start":
        start()
    elif cmd == "cmd":
        print(json.dumps(request(" ".join(rest))))
    elif cmd == "type":
        type_text(" ".join(rest))
    elif cmd == "verify":
        verify()
    elif cmd == "disk":
        disk(rest or ["ls"])
    elif cmd == "tools":
        tools()
    else:
        die(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
