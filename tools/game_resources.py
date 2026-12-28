"""在独立播放器副本写入 Windows 图标、启动参数和可选游戏数据。"""

import ctypes as ct
from io import BytesIO
import json
import struct

from PIL import Image, ImageOps


def icons(source):
    with Image.open(source) as image:
        if max(image.size) > 4096:
            raise ValueError("图标边长不能超过 4096")
        square = ImageOps.pad(image.convert("RGBA"), (256, 256), method=Image.Resampling.LANCZOS)
    png = BytesIO()
    square.save(png, "PNG")
    ico = BytesIO()
    square.save(ico, "ICO", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    return png.getvalue(), ico.getvalue()


def icon_resources(ico):
    # ICO 最后四字节是图像偏移，RT_GROUP_ICON 改存两字节资源编号。
    count = struct.unpack_from("<H", ico, 4)[0]
    group = bytearray(ico[:6])
    for index in range(count):
        at = 6 + 16 * index
        length, offset = struct.unpack_from("<II", ico, at + 8)
        group.extend(ico[at:at+12] + struct.pack("<H", index + 1))
        yield 3, index + 1, ico[offset:offset+length]
    yield 14, 1, bytes(group)


def embed(exe, config, ico=None, bundle=None):
    """只对临时目录中的副本操作。资源编号见 src/player/bundle.hpp。"""
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    begin = kernel.BeginUpdateResourceW
    begin.argtypes = [ct.c_wchar_p, ct.c_int]
    begin.restype = ct.c_void_p
    update = kernel.UpdateResourceW
    update.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_ushort, ct.c_void_p, ct.c_uint32]
    end = kernel.EndUpdateResourceW
    end.argtypes = [ct.c_void_p, ct.c_int]
    items = [(10, 214, json.dumps(config).encode("utf8"))]
    if ico:
        items.extend(icon_resources(ico))
    if bundle:
        items.extend((10, key, value) for key, value in bundle.items())
    handle = begin(str(exe), False)
    if not handle:
        raise ct.WinError(ct.get_last_error())
    try:
        for kind, key, data in items:
            # MinGW windres 为原图标生成的语言是 0x409。
            if not update(handle, kind, key, 0x409, data, len(data)):
                raise ct.WinError(ct.get_last_error())
    except BaseException:
        end(handle, True)
        raise
    if not end(handle, False):
        raise ct.WinError(ct.get_last_error())
