"""Compile Lua scripts with the game's own lua51.dll.
Usage: python tools/luacheck.py <game folder> <script> [<script> ...]
"""
import ctypes
import os
import sys

game, scripts = sys.argv[1], sys.argv[2:]
dll = ctypes.CDLL(os.path.join(game, "lua51.dll"))
dll.luaL_newstate.restype = ctypes.c_void_p
dll.luaL_loadbuffer.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]
dll.lua_tolstring.restype = ctypes.c_char_p
dll.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]

bad = 0
for path in scripts:
    with open(path, "rb") as f:
        buf = f.read()
    L = dll.luaL_newstate()
    if dll.luaL_loadbuffer(L, buf, len(buf), b"@" + path.encode()) == 0:
        print("OK  ", path)
    else:
        bad += 1
        print("FAIL", path, dll.lua_tolstring(L, -1, None).decode("latin1"))
sys.exit(1 if bad else 0)
