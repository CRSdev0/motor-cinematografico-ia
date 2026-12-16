"""Acota el proceso y los codificadores que heredan su afinidad."""
import os
import sys


def limit_cpu():
    if sys.platform == "win32":
        import ctypes as c
        k = c.WinDLL("kernel32", use_last_error=True)
        handle = c.c_void_p(-1)
        mask, system = c.c_size_t(), c.c_size_t()
        if not k.GetProcessAffinityMask(handle,c.byref(mask),c.byref(system)):
            raise c.WinError(c.get_last_error())
        ids = [i for i in range(8*c.sizeof(mask)) if mask.value & (1 << i)]
        chosen = ids[::2][:2] if len(ids)>2 else ids
        if not k.SetProcessAffinityMask(handle,c.c_size_t(sum(1 << i for i in chosen))):
            raise c.WinError(c.get_last_error())
        return chosen
    if hasattr(os,"sched_getaffinity"):
        ids = sorted(os.sched_getaffinity(0))[:2]
        os.sched_setaffinity(0,ids)
        return ids
    return None

