import olefile, struct

def workbook_stream(fn):
    ole = olefile.OleFileIO(fn)
    data = ole.openstream('Workbook').read()
    ole.close()
    return data

def records(buf, start=0, end=None):
    """Yield (offset, rec_type, length, data) walking the CONTINUE chain transparently."""
    if end is None: end = len(buf)
    i = start
    while i + 4 <= end:
        rt, ln = struct.unpack_from('<HH', buf, i)
        if i + 4 + ln > end: break
        yield (i, rt, ln, buf[i+4:i+4+ln])
        i += 4 + ln

def merged(buf, start, end):
    """Yield records with CONTINUE joined: (offset, rt, data)."""
    it = records(buf, start, end)
    pending = None
    for off, rt, ln, d in it:
        if rt == 0x003C:  # CONTINUE
            if pending: pending = (pending[0], pending[1], pending[2] + d)
            continue
        if pending: yield pending
        pending = (off, rt, d)
    if pending: yield pending
