"""Allow the windowed portable EXE to also serve terminal/piped CLI callers."""
import os,sys

def attach():
 if os.name!='nt':return
 # Consistent encoding for terminals, redirected logs and assistant callers.
 for name in ('stdin','stdout','stderr'):
  stream=getattr(sys,name)
  if stream is not None and hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='replace')
 if all(getattr(sys,n) is not None for n in ('stdin','stdout','stderr')):return
 import ctypes,msvcrt
 from ctypes import wintypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.GetStdHandle.argtypes=[wintypes.DWORD];kernel.GetStdHandle.restype=wintypes.HANDLE
 kernel.GetCurrentProcess.restype=wintypes.HANDLE
 kernel.DuplicateHandle.argtypes=[wintypes.HANDLE,wintypes.HANDLE,wintypes.HANDLE,ctypes.POINTER(wintypes.HANDLE),wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
 kernel.AttachConsole(wintypes.DWORD(-1).value)
 for name,number,mode in [('stdin',-10,'r'),('stdout',-11,'w'),('stderr',-12,'w')]:
  if getattr(sys,name) is not None:continue
  handle=kernel.GetStdHandle(wintypes.DWORD(number).value);copy=wintypes.HANDLE()
  process=kernel.GetCurrentProcess()
  if handle and handle!=wintypes.HANDLE(-1).value and kernel.DuplicateHandle(process,handle,process,ctypes.byref(copy),0,False,2):
   fd=msvcrt.open_osfhandle(copy.value,os.O_RDONLY if mode=='r' else os.O_WRONLY)
   setattr(sys,name,os.fdopen(fd,mode,encoding='utf-8',errors='replace',buffering=1))
