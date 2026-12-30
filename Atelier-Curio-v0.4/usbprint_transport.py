import ctypes as c, ctypes.wintypes as w, time, json
K=c.WinDLL('kernel32',use_last_error=True)
class OV(c.Structure):
    _fields_=[('Internal',c.c_size_t),('InternalHigh',c.c_size_t),('Offset',w.DWORD),('OffsetHigh',w.DWORD),('hEvent',w.HANDLE)]
K.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE];K.CreateFileW.restype=w.HANDLE
K.CreateEventW.argtypes=[c.c_void_p,w.BOOL,w.BOOL,w.LPCWSTR];K.CreateEventW.restype=w.HANDLE
K.CloseHandle.argtypes=[w.HANDLE];K.CloseHandle.restype=w.BOOL
K.ReadFile.argtypes=K.WriteFile.argtypes=[w.HANDLE,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.POINTER(OV)]
K.ReadFile.restype=K.WriteFile.restype=w.BOOL
K.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];K.WaitForSingleObject.restype=w.DWORD
K.GetOverlappedResult.argtypes=[w.HANDLE,c.POINTER(OV),c.POINTER(w.DWORD),w.BOOL];K.GetOverlappedResult.restype=w.BOOL
K.CancelIoEx.argtypes=[w.HANDLE,c.POINTER(OV)];K.CancelIoEx.restype=w.BOOL
class USBPrint:
    def __init__(self,path,timeout=3000):
        self.h=K.CreateFileW(path,0xC0000000,3,None,3,0x40000000,None);self.timeout=timeout;self.buf=bytearray()
        if self.h==c.c_void_p(-1).value: raise c.WinError(c.get_last_error())
    def transfer(self,cmd=None,size=256):
        b=c.create_string_buffer(cmd,len(cmd)) if cmd is not None else c.create_string_buffer(size); n=w.DWORD(0);o=OV();o.hEvent=K.CreateEventW(None,True,False,None)
        try:
            func=K.ReadFile if cmd is None else K.WriteFile
            if not func(self.h,b,len(b),c.byref(n),c.byref(o)):
                err=c.get_last_error()
                if err!=997: raise c.WinError(err)
                if K.WaitForSingleObject(o.hEvent,self.timeout)!=0:
                    K.CancelIoEx(self.h,c.byref(o));K.GetOverlappedResult(self.h,c.byref(o),c.byref(n),True);raise TimeoutError('USB request timed out')
                if not K.GetOverlappedResult(self.h,c.byref(o),c.byref(n),False):raise c.WinError(c.get_last_error())
            return bytes(b.raw[:n.value]) if cmd is None else n.value
        finally: K.CloseHandle(o.hEvent)
    def write(self,data):
        n=self.transfer(data)
        if n!=len(data):raise IOError('Short USB write')
        return n
    def flush(self):pass
    def read_until(self,delimiter=b'\x03',size=256):
        while delimiter not in self.buf and len(self.buf)<size:
            data=self.transfer(size=size-len(self.buf))
            if not data:break
            self.buf.extend(data)
        i=self.buf.find(delimiter); n=i+len(delimiter) if i>=0 else len(self.buf); result=bytes(self.buf[:n]);del self.buf[:n];return result
    def close(self):
        if self.h is not None:K.CloseHandle(self.h);self.h=None
if __name__=='__main__':
    from curio import Curio, ETX
    path=r'\\?\USB#VID_0B4D&PID_113D#327901H#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}';d=Curio();log=[]
    try:
        d.link=USBPrint(path);print('USB opened',flush=True);d.firmware=d._query(b'FG'+ETX);print('firmware',d.firmware,flush=True)
        for i in range(5):
            row={'status':d.status()[0],'position':d.position()};log.append(row); print(row,flush=True);time.sleep(.4)
    except Exception as e:log.append({'error':str(e)});print(type(e).__name__,str(e),flush=True)
    finally: d.close();open(r'D:\Curio2-REA-Diagnostic\usb-read-only.json','w').write(json.dumps(log,indent=2))
