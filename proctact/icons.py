"""Read embedded icon resources without launching an executable."""
from __future__ import annotations
import os
from PIL import Image, ImageDraw


def brand_icon(size=64):
    image=Image.new('RGBA',(size,size),(0,0,0,0));d=ImageDraw.Draw(image)
    d.rounded_rectangle((1,1,size-2,size-2),radius=size//4,fill='#69e8b6')
    d.line([(size*.22,size*.70),(size*.39,size*.43),(size*.52,size*.57),(size*.78,size*.24)],fill='#103b32',width=max(3,size//11),joint='curve')
    return image


def executable_icon(path,size=32,bg='#15263a'):
    if os.name!='nt' or not path:return None
    import ctypes as c
    from ctypes import wintypes as w
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.GetDriveTypeW.argtypes=[w.LPCWSTR];kernel.GetDriveTypeW.restype=w.UINT
    drive=os.path.splitdrive(path)[0]
    if not drive or kernel.GetDriveTypeW(drive+'\\') not in (2,3,6) or not os.path.isfile(path):return None
    shell=c.WinDLL('shell32',use_last_error=True);user=c.WinDLL('user32',use_last_error=True);gdi=c.WinDLL('gdi32',use_last_error=True)
    H=c.c_void_p
    class Header(c.Structure):
        _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),('image_size',w.DWORD),('xppm',w.LONG),('yppm',w.LONG),('used',w.DWORD),('important',w.DWORD)]
    shell.ExtractIconExW.argtypes=[w.LPCWSTR,c.c_int,c.POINTER(H),c.POINTER(H),w.UINT];shell.ExtractIconExW.restype=w.UINT
    user.DestroyIcon.argtypes=[H];user.DestroyIcon.restype=w.BOOL
    user.DrawIconEx.argtypes=[H,c.c_int,c.c_int,H,c.c_int,c.c_int,w.UINT,H,w.UINT];user.DrawIconEx.restype=w.BOOL
    gdi.CreateCompatibleDC.argtypes=[H];gdi.CreateCompatibleDC.restype=H
    gdi.CreateDIBSection.argtypes=[H,c.POINTER(Header),w.UINT,c.POINTER(H),H,w.DWORD];gdi.CreateDIBSection.restype=H
    gdi.SelectObject.argtypes=[H,H];gdi.SelectObject.restype=H
    gdi.DeleteObject.argtypes=[H];gdi.DeleteObject.restype=w.BOOL
    gdi.DeleteDC.argtypes=[H];gdi.DeleteDC.restype=w.BOOL
    icon=H();dc=bmp=old=None
    try:
        if shell.ExtractIconExW(path,0,c.byref(icon),None,1)!=1 or not icon.value:return None
        dc=gdi.CreateCompatibleDC(None)
        if not dc:return None
        header=Header(c.sizeof(Header),size,-size,1,32,0,size*size*4,0,0,0,0);bits=H()
        bmp=gdi.CreateDIBSection(dc,c.byref(header),0,c.byref(bits),None,0)
        if not bmp or not bits.value:return None
        old=gdi.SelectObject(dc,bmp)
        rgb=bytes.fromhex(bg.lstrip('#'));raw=bytes([rgb[2],rgb[1],rgb[0],255])*(size*size);c.memmove(bits,raw,len(raw))
        if not user.DrawIconEx(dc,0,0,icon,size,size,0,None,3):return None
        gdi.GdiFlush()
        return Image.frombytes('RGB',(size,size),c.string_at(bits,size*size*4),'raw','BGRX')
    finally:
        if old and dc:gdi.SelectObject(dc,old)
        if bmp:gdi.DeleteObject(bmp)
        if dc:gdi.DeleteDC(dc)
        if icon.value:user.DestroyIcon(icon)
