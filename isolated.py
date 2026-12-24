"""One disposable interpreter per calculation. No inherited service sockets."""

import json
import subprocess
import sys
from pathlib import Path

MAX_REPLY = 8 * 1024 * 1024


class CalculationLimit(ValueError):
    """Keep the current draft intact if a worker terminates prematurely."""


def calculate(cells):
    request = json.dumps(cells, allow_nan=False).encode("ascii")
    try:
        child = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve())],
            input=request,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=True,
            close_fds=True,
        )
        return json.loads(child.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError) as e:
        raise CalculationLimit("Лимит ресурсов или ошибка вычислителя") from e


def restrict_linux(memory_mb=256):
    import ctypes as c
    import errno
    import resource

    for key, maximum in [
        (resource.RLIMIT_CPU, 2),
        (resource.RLIMIT_AS, memory_mb << 20),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0),
    ]:
        hard = resource.getrlimit(key)[1]
        limit = maximum if hard == resource.RLIM_INFINITY else min(maximum, hard)
        resource.setrlimit(key, (limit, limit))

    # With inherited descriptors closed, deny creation of sockets and io_uring.
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [c.c_uint32]
    lib.seccomp_init.restype = c.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
    lib.seccomp_load.argtypes = [c.c_void_p]
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("seccomp_init")
    deny = 0x00050000 | errno.EPERM
    for name in (b"socket", b"socketpair", b"io_uring_setup"):
        number = lib.seccomp_syscall_resolve_name(name)
        if number < 0 or lib.seccomp_rule_add(ctx, deny, number, 0):
            raise RuntimeError("seccomp_rule_add")
    if lib.seccomp_load(ctx):
        raise RuntimeError("seccomp_load")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from engine import calculate as evaluate

    if sys.platform == "linux":
        restrict_linux()
    data = evaluate(json.load(sys.stdin.buffer))
    reply = json.dumps(data, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(reply) > MAX_REPLY:
        raise CalculationLimit("Слишком большой результат")
    sys.stdout.buffer.write(reply)
else:
    from engine import ENGINE_VERSION as ENGINE_VERSION
