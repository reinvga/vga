"""fastuc.py - thinner Python calls into Unicorn for the emulator's hot paths.

    from fastuc import speed_up
    speed_up(mu)            # mu: a unicorn.Uc; returns True when the fast calls are in place

The emulator spends most of its time in callbacks Unicorn makes into Python (a planar video memory
access, an IN or OUT, a software interrupt) and in the register and memory calls those callbacks
make. Unicorn 2.1.4's Python binding puts two Python frames in front of each callback (uccallback's
exception guard, then a per-type adapter) and, for each register access, picks the value type with
a generator over the special register ranges. speed_up replaces, on the one Uc instance:

- hook_add, for the hook types the emulator uses many times a run (UC_HOOK_MEM_READ,
  UC_HOOK_MEM_WRITE, UC_HOOK_INSN for IN and OUT, UC_HOOK_INTR, UC_HOOK_CODE, UC_HOOK_BLOCK): one
  Python frame calls the callback, with the same guard as uccallback (the first exception a
  callback raises is kept, emulation stops, emu_start raises it); other hook types go to Unicorn's
  own hook_add;
- reg_read and reg_write, for the registers whose value type is the plain 64-bit integer (all the
  ones the emulator uses): one uc_reg_read or uc_reg_write call; the others, and any aux argument,
  go to Unicorn's own methods;
- mem_write: one uc_mem_write call.

What the callbacks see and what the calls return are the same as with Unicorn's methods; only the
Python layers between them are fewer. The internals used (uclib, _uch, _callbacks, _hook_exception,
the private hook registration) are the ones of unicorn 2.1.4, the version pyproject.toml pins; with
another version speed_up changes nothing and returns False, so the emulator runs on the public API.
"""
import ctypes
from typing import Any, Callable

import unicorn
from unicorn.unicorn_const import (UC_ERR_OK, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_HOOK_INSN, UC_HOOK_INTR,
                                   UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE)
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

VERSION = '2.1.4'                                       # the binding whose internals this module knows


def speed_up(mu: Any) -> bool:
    """Put the fast calls on mu (see the module docstring); False, changing nothing, when the binding is
    not the one this module knows."""
    try:
        from unicorn.unicorn_py3 import unicorn as ucmod
        from unicorn.unicorn_py3.arch import intel
        lib, uch = ucmod.uclib, mu._uch
        add = mu._Uc__do_hook_add
        mu._callbacks, mu._hook_exception           # noqa: B018 - both must exist
    except (ImportError, AttributeError):
        return False
    if unicorn.__version__ != VERSION:
        return False
    UcError, u64 = ucmod.UcError, ctypes.c_uint64
    plain: dict[int, bool] = {}                         # register id -> its value type is c_uint64
    buf = u64()
    lib_read, lib_write, lib_mem_write = lib.uc_reg_read, lib.uc_reg_write, lib.uc_mem_write
    reg_read0, reg_write0, hook_add0 = mu.reg_read, mu.reg_write, mu.hook_add

    def is_plain(reg_id: int) -> bool:
        p = plain.get(reg_id)
        if p is None:
            p = plain[reg_id] = mu._select_reg_class(reg_id) is u64
        return p

    def reg_read(reg_id: int, aux: Any = None) -> Any:
        if aux is not None or not is_plain(reg_id):
            return reg_read0(reg_id, aux)
        buf.value = 0                                   # a 16-bit register fills only its 2 bytes
        status = lib_read(uch, reg_id, ctypes.byref(buf))
        if status != UC_ERR_OK:
            raise UcError(status, reg_id)
        return buf.value

    def reg_write(reg_id: int, value: Any) -> None:
        if not is_plain(reg_id):
            return reg_write0(reg_id, value)
        status = lib_write(uch, reg_id, ctypes.byref(u64(value)))
        if status != UC_ERR_OK:
            raise UcError(status, reg_id)
        return None

    def mem_write(address: int, data: bytes) -> None:
        size = len(data)
        status = lib_mem_write(uch, address, data, size)
        if status != UC_ERR_OK:
            raise UcError(status, address, size)

    def failed(e: BaseException) -> None:
        """What uccallback does with an exception from a callback: keep the first, stop emulation."""
        if mu._hook_exception is None:
            mu._hook_exception = e
        mu.emu_stop()

    def hook_add(htype: int, callback: Callable[..., Any], user_data: Any = None, begin: int = 1, end: int = 0,
                 aux1: int = 0, aux2: int = 0) -> int:
        ud = user_data
        if htype in (UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE):
            def mem_cb(h: Any, acc: int, addr: int, size: int, val: int, key: Any) -> None:
                try:
                    callback(mu, acc, addr, size, val, ud)
                except BaseException as e:
                    failed(e)
            return add(htype, ucmod.HOOK_MEM_ACCESS_CFUNC(mem_cb), begin, end)
        if htype in (UC_HOOK_CODE, UC_HOOK_BLOCK):
            def code_cb(h: Any, addr: int, size: int, key: Any) -> None:
                try:
                    callback(mu, addr, size, ud)
                except BaseException as e:
                    failed(e)
            return add(htype, ucmod.HOOK_CODE_CFUNC(code_cb), begin, end)
        if htype == UC_HOOK_INTR:
            def intr_cb(h: Any, n: int, key: Any) -> None:
                try:
                    callback(mu, n, ud)
                except BaseException as e:
                    failed(e)
            return add(htype, ucmod.HOOK_INTR_CFUNC(intr_cb), begin, end)
        if htype == UC_HOOK_INSN and aux1 == UC_X86_INS_IN:
            def in_cb(h: Any, port: int, size: int, key: Any) -> int:
                try:
                    return callback(mu, port, size, ud)
                except BaseException as e:
                    failed(e)
                    return 0
            return add(htype, intel.HOOK_INSN_IN_CFUNC(in_cb), begin, end, ctypes.c_int(aux1))
        if htype == UC_HOOK_INSN and aux1 == UC_X86_INS_OUT:
            def out_cb(h: Any, port: int, size: int, val: int, key: Any) -> None:
                try:
                    callback(mu, port, size, val, ud)
                except BaseException as e:
                    failed(e)
            return add(htype, intel.HOOK_INSN_OUT_CFUNC(out_cb), begin, end, ctypes.c_int(aux1))
        return hook_add0(htype, callback, user_data, begin, end, aux1, aux2)

    mu.reg_read, mu.reg_write, mu.mem_write, mu.hook_add = reg_read, reg_write, mem_write, hook_add
    return True
