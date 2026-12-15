"""Kernel confinement for the local arm64 supplier worker and signature readback."""
import ctypes
import errno
import os
from pathlib import Path
import socket

# Linux arm64 UAPI. Require ABI 5 so truncate and device ioctl are mediated.
CREATE_RULESET, ADD_RULE, RESTRICT_SELF = 444, 445, 446
EXECUTE, WRITE_FILE, READ_FILE, READ_DIR = (1 << bit for bit in range(4))
REFER, TRUNCATE, IOCTL_DEV = (1 << bit for bit in (13, 14, 15))
# A request may contain bytes and ordinary directories. It cannot create
# devices, Unix sockets, FIFOs, symlinks, or links across directory boundaries.
REQUEST = WRITE_FILE | READ_FILE | READ_DIR | TRUNCATE | sum(1 << bit for bit in (4, 5, 7, 8))
SECCOMP = Path('/usr/lib/aarch64-linux-gnu/libseccomp.so.2.5.4')
SECCOMP_SHA = '37ab5fe229e2edbd12350516158d4940337ceec093f0a498583636a0b4b54375'


class Ruleset(ctypes.Structure):
    _fields_ = [('handled_access_fs', ctypes.c_uint64)]


class PathRule(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('allowed_access', ctypes.c_uint64), ('parent_fd', ctypes.c_int32)]


def syscall(libc, number, *arguments):
    result = libc.syscall(number, *arguments)
    if result < 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), f'Landlock syscall {number}')
    return result


def files(libc, rules):
    abi = syscall(libc, CREATE_RULESET, 0, 0, 1)
    if abi < 5:
        raise RuntimeError(f'Delivery requires Landlock ABI >=5, found {abi}')
    handled = Ruleset((IOCTL_DEV << 1) - 1)
    ruleset = syscall(libc, CREATE_RULESET, ctypes.byref(handled), ctypes.sizeof(handled), 0)
    try:
        for path, access in rules:
            target = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathRule(access, target)
                syscall(libc, ADD_RULE, ruleset, 1, ctypes.byref(rule), 0)
            finally:
                os.close(target)
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), 'PR_SET_NO_NEW_PRIVS')
        syscall(libc, RESTRICT_SELF, ruleset, 0)
    finally:
        os.close(ruleset)
    return abi


def init_seccomp(sha):
    if SECCOMP.resolve(strict=True) != SECCOMP or sha(SECCOMP) != SECCOMP_SHA:
        raise RuntimeError('Linux libseccomp bytes changed')
    library = ctypes.CDLL(str(SECCOMP))
    library.seccomp_init.argtypes = [ctypes.c_uint32]
    library.seccomp_init.restype = ctypes.c_void_p
    library.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    library.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    library.seccomp_load.argtypes = [ctypes.c_void_p]
    library.seccomp_release.argtypes = [ctypes.c_void_p]
    return library


def process(library):
    allow = 0x7fff0000
    deny = 0x00050000 | errno.EPERM
    context = library.seccomp_init(allow)
    if not context:
        raise RuntimeError('seccomp_init')
    try:
        # The worker inherits only pipes. Block all new sockets and alternate
        # avenues for creating processes, opening foreign FDs or performing I/O.
        names = ('socket', 'socketpair', 'execve', 'execveat', 'clone', 'clone3', 'fork', 'vfork',
                 'io_uring_setup', 'io_uring_enter', 'io_uring_register', 'ptrace',
                 'process_vm_readv', 'process_vm_writev', 'pidfd_getfd', 'open_by_handle_at',
                 'kill', 'tkill', 'tgkill', 'pidfd_send_signal')
        for name in names:
            number = library.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and library.seccomp_rule_add(context, deny, number, 0) != 0:
                raise RuntimeError(f'seccomp rule failed for {name}')
        if library.seccomp_load(context) != 0:
            raise RuntimeError('seccomp_load')
    finally:
        library.seccomp_release(context)


def restrict(rules, sha):
    libc = ctypes.CDLL(None, use_errno=True)
    library = init_seccomp(sha)
    abi = files(libc, rules)
    process(library)
    return abi


def denied(callback, error, label):
    try:
        callback()
    except OSError as failure:
        if failure.errno == error:
            return error
        raise
    raise RuntimeError(f'Kernel sandbox probe unexpectedly succeeded: {label}')


def probe_request(scratch, abi):
    network = denied(socket.socket, errno.EPERM, 'socket')
    local_ipc = denied(socket.socketpair, errno.EPERM, 'socketpair')
    outside_read = denied(lambda: Path('/etc/passwd').read_bytes(), errno.EACCES, 'outside read')
    outside = scratch.parent / (scratch.name + '.denied')
    outside_write = denied(lambda: outside.touch(exist_ok=False), errno.EACCES, 'outside write')
    inside = scratch / 'probe'
    inside.write_bytes(b'request')
    if inside.read_bytes() != b'request':
        raise RuntimeError('Kernel sandbox request probe')
    inside.unlink()
    return dict(landlock_abi=abi, socket_errno=network, socketpair_errno=local_ipc,
                outside_read_errno=outside_read, outside_write_errno=outside_write,
                inside_read_write=True, uid=os.getuid())
