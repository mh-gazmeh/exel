import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records

NAMES = {
 0x000A:'EOF',0x0809:'BOF',0x0085:'BOUNDSHEET',0x0200:'DIMENSIONS',0x0208:'ROW',
 0x0006:'FORMULA',0x0207:'STRING',0x00D7:'DBCELL',0x00FD:'LABELSST',0x027E:'RK',
 0x00BD:'MULRK',0x0203:'NUMBER',0x0201:'BLANK',0x00BE:'MULBLANK',0x01BE:'DV',
 0x01B2:'DVAL',0x005D:'OBJ',0x01B6:'TXO',0x003C:'CONTINUE',0x00FC:'SST',0x0081:'WSBOOL',
 0x0225:'DEFAULTROWHEIGHT',0x007D:'COLINFO',0x00E5:'MERGEDCELLS',0x01BA:'CODENAME',
 0x0009:'BOF2',0x0016:'EXTERNCOUNT',0x0017:'EXTERNSHEET',0x0018:'NAME',0x000C:'CALCCOUNT',
 0x000D:'CALCMODE',0x0293:'STYLE',0x00E0:'XF',0x0031:'FONT',0x0867:'SHEETPROTECTION',
 0x0202:'INTEGER',
}
def name(rt): return NAMES.get(rt, f"0x{rt:04X}")

def sheets(buf):
    out=[]
    for off,rt,ln,d in records(buf):
        if rt==0x0085:
            pos,=struct.unpack_from('<I',d,0)
            vt=d[4]; cch=d[5]; flags=d[6]
            s=d[7:7+cch]
            nm=s.decode('utf-16-le') if flags&1 else s.decode('latin-1')
            out.append((nm,pos,vt))
        if rt==0x000A and out: break
    return out

def sheet_bounds(buf, pos):
    # find EOF that terminates this substream, following CONTINUE
    i=pos
    while i+4<=len(buf):
        rt,ln=struct.unpack_from('<HH',buf,i)
        if rt==0x000A: return i, i+4+ln
        i+=4+ln
    return None,None

if __name__=='__main__':
    fn=sys.argv[1]
    buf=workbook_stream(fn)
    print("stream len",len(buf))
    for nm,pos,vt in sheets(buf):
        e0,e1=sheet_bounds(buf,pos)
        print(f"SHEET {nm!r} vis={vt} pos={pos} eof@{e0} end={e1}")
        from collections import Counter
        c=Counter()
        for off,rt,ln,d in records(buf,pos,e1):
            c[name(rt)]+=1
        print("   ",dict(c.most_common()))
