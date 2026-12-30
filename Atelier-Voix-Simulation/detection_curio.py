import ctypes as c

def presence():
    try:
        cm=c.WinDLL("cfgmgr32")
        size=c.c_ulong()
        if cm.CM_Get_Device_ID_List_SizeW(c.byref(size),None,0x100): raise OSError()
        buf=c.create_unicode_buffer(size.value)
        if cm.CM_Get_Device_ID_ListW(None,buf,size.value,0x100): raise OSError()
        ids=buf[:].upper().split(chr(0))
        return dict(usb_present=any(i.startswith("USB\\VID_0B4D&PID_113D\\") for i in ids),
                    bluetooth_reference_locale=any(i.startswith("BTHENUM\\DEV_001B41CC01ED\\") for i in ids))
    except (OSError,AttributeError):
        return dict(usb_present=None,bluetooth_reference_locale=None)
