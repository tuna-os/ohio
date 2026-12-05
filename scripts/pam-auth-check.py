#!/usr/bin/python3
"""Authenticate a user through a PAM service the way GDM does, answering
every password prompt with the given password.

    pam-auth-check.py <service> <user> <password>

Run as root. Exits 0 when pam_authenticate succeeds. The e2e uses it to run
the gdm-password stack (and pam_oo7 in it) without a display.
"""
import ctypes
import ctypes.util
import sys

PAM_PROMPT_ECHO_OFF = 1
PAM_PROMPT_ECHO_ON = 2


class PamMessage(ctypes.Structure):
    _fields_ = [("msg_style", ctypes.c_int), ("msg", ctypes.c_char_p)]


class PamResponse(ctypes.Structure):
    _fields_ = [("resp", ctypes.c_void_p), ("resp_retcode", ctypes.c_int)]


CONV_FUNC = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int,
                             ctypes.POINTER(ctypes.POINTER(PamMessage)),
                             ctypes.POINTER(ctypes.POINTER(PamResponse)), ctypes.c_void_p)


class PamConv(ctypes.Structure):
    _fields_ = [("conv", CONV_FUNC), ("appdata_ptr", ctypes.c_void_p)]


def main():
    service, user, password = sys.argv[1:4]
    libc = ctypes.CDLL(ctypes.util.find_library("c"))
    libc.calloc.restype = ctypes.c_void_p
    libc.strdup.restype = ctypes.c_void_p
    libc.strdup.argtypes = [ctypes.c_char_p]
    pam = ctypes.CDLL(ctypes.util.find_library("pam") or "libpam.so.0")

    def conv(count, messages, response, _data):
        # PAM frees the responses, so they come from the C allocator.
        array = libc.calloc(count, ctypes.sizeof(PamResponse))
        replies = ctypes.cast(array, ctypes.POINTER(PamResponse))
        for i in range(count):
            if messages[i].contents.msg_style in (PAM_PROMPT_ECHO_OFF, PAM_PROMPT_ECHO_ON):
                answer = password if messages[i].contents.msg_style == PAM_PROMPT_ECHO_OFF else user
                replies[i].resp = libc.strdup(answer.encode())
        response[0] = replies
        return 0

    callback = CONV_FUNC(conv)
    handle = ctypes.c_void_p()
    pam.pam_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(PamConv),
                              ctypes.POINTER(ctypes.c_void_p)]
    pam.pam_authenticate.argtypes = [ctypes.c_void_p, ctypes.c_int]
    pam.pam_end.argtypes = [ctypes.c_void_p, ctypes.c_int]
    pam.pam_strerror.restype = ctypes.c_char_p
    pam.pam_strerror.argtypes = [ctypes.c_void_p, ctypes.c_int]
    status = pam.pam_start(service.encode(), user.encode(),
                           ctypes.byref(PamConv(callback, None)), ctypes.byref(handle))
    if status != 0:
        sys.exit(f"pam_start({service}): {status}")
    status = pam.pam_authenticate(handle, 0)
    message = pam.pam_strerror(handle, status).decode()
    pam.pam_end(handle, status)
    print(f"pam_authenticate({service}, {user}): {message}")
    sys.exit(0 if status == 0 else 1)


if __name__ == "__main__":
    main()
