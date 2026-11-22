---
name: nasm
description: Use when NASM is needed to build the ROM or the DOS tools - nasm/nasm-3.02/nasm missing, a "not 3.02" build error, a fresh clone, or CI setup. NASM 3.02 is never installed from the system or built from source; the prebuilt nasm-3.02-linux-x86_64.tgz is downloaded from this repository's GitHub release ci_files, checked against its SHA-256, and unpacked into the repo.
---

# NASM 3.02

The ROM and the DOS tools are built with NASM 3.02, exactly: 3.01 assembles `jmp near` as a short
jump and shifts the ROM header (see the `Makefile`), and the build stops if the assembler is not
3.02 (`make nasm-check`). Never use a system NASM (`apt`, `nasm` on `PATH`) or build one from
source: use the prebuilt NASM 3.02 from this repository's GitHub release.

| | |
|---|---|
| Release | this repository's release (was [reinvga/bios](https://github.com/reinvga/bios)), tag `ci_files` (with an underscore) |
| Asset | `nasm-3.02-linux-x86_64.tgz` (Linux x86-64) |
| SHA-256 | `000d9032d2cdd225cd92b884e3e3352fae2f2d3af0157c1de8c4a0a33d7a6952` (pinned as `NASM_SHA256` in the `Makefile`; in the release as `nasm-3.02-linux-x86_64_SHA256.txt`, which CI checks against) |
| Unpacks to | `nasm/nasm-3.02/nasm` |

## Fetch it

At the top of the repository:

    gh release download ci_files -p nasm-3.02-linux-x86_64.tgz
    echo "000d9032d2cdd225cd92b884e3e3352fae2f2d3af0157c1de8c4a0a33d7a6952  nasm-3.02-linux-x86_64.tgz" | sha256sum -c
    tar xzf nasm-3.02-linux-x86_64.tgz
    nasm/nasm-3.02/nasm -v        # NASM version 3.02 ...

If the hash does not match, stop and tell the user; never unpack or use it. The tarball and
`nasm/` are not in git (`.gitignore`: `/nasm/`, `nasm-3*`). If the release or the asset is missing,
stop and tell the user: don't fall back to another NASM.

## Use it

- `make` uses `nasm/nasm-3.02/nasm` when it is there, for the tools and the ROM alike. With only
  the tarball present, `make` checks its SHA-256 and unpacks it itself. `NASM=/path/to/nasm`
  overrides.
- CI (`.github/workflows/build.yml`) downloads the same asset and its
  `nasm-3.02-linux-x86_64_SHA256.txt` from the same release with
  `gh release download ci_files -R "$GITHUB_REPOSITORY"`, checks it with `sha256sum -c` and
  unpacks it.
