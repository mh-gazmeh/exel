import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_CELL
from collections import Counter

def colL(c):
    s=''; c+=1
    while c: c,r=divmod(c-1,26); s=chr(65+r)+s
    return s

fn=sys.argv[1]
buf=workbook_stream(fn); bk=xlrd.open_workbook(fn)
# find List sheet
pos=None
for off,rt,ln,d in records(buf):
    if rt==0x0085:
        p,=struct.unpack_from('<I',d,0); cch=d[6]; fl=d[7]; s=d[8:8+cch*(2 if fl&1 else 1)]
        if s.decode('utf-16-le' if fl&1 else 'latin-1')=='List': pos=p
    if rt==0x000A and pos is not None: break
end=None; i=pos
while i+4<=len(buf):
    rt,ln=struct.unpack_from('<HH',buf,i)
    if rt==0x000A: end=i+4+ln; break
    i+=4+ln
print(f"{fn}\n  List substream: {pos}..{end}  ({end-pos} bytes)")

pend=None; seq=[]
for off,rt,ln,d in records(buf,pos,end):
    if rt==0x003C:
        if pend: pend=(pend[0],pend[1],pend[2]+d)
        continue
    if pend: seq.append(pend)
    pend=(off,rt,d)
seq.append(pend)

for off,rt,d in seq:
    if rt==0x0200:
        r1,r2,c1,c2,gr=struct.unpack_from('<HHHHH',d,0)
        print(f"  DIMENSIONS rows {r1+1}..{r2} cols {colL(c1)}..{colL(c2-1)} (raw r1={r1} r2={r2} c1={c1} c2={c2})")
    if rt==0x0080:
        flags,=struct.unpack_from('<H',d,0)
        print(f"  GRIDSET/0x0080? flags={flags:#x}")
    if rt==0x0867:
        print(f"  SHEETPROTECTION @off={off} len={len(d)} raw={d[:8].hex(' ')}")

# DV / DVAL
for off,rt,d in seq:
    if rt==0x01B2:
        flags,opt,ndv,pos0=struct.unpack_from('<HHHI',d,0)
        print(f"  DVAL ndv={ndv} firstDV_pos={pos0}")
    if rt==0x01BE:
        opt,=struct.unpack_from('<H',d,0); vtype=d[2]; err=d[3]; ime=d[4]; oper=d[5]
        print(f"  DV @off={off} len={len(d)} type={vtype} optflags={opt:#x} errstyle={err} operator={oper}")
        i2=10; L1,=struct.unpack_from('<H',d,i2); i2+=2
        f1=d[i2:i2+L1]; i2+=L1
        L2,=struct.unpack_from('<H',d,i2); i2+=2
        f2=d[i2:i2+L2]; i2+=L2
        try:
            t1=decompile_formula(bk,f1,L1,FMLA_TYPE_CELL,r1c1=0)
        except Exception as e: t1=f"<err {e}>"
        print(f"     formula1 len={L1} -> {t1!r}")
        print(f"     formula2 len={L2} raw={f2.hex(' ')[:80]}")
        n,=struct.unpack_from('<H',d,i2); i2+=2
        rngs=[]
        for k in range(n):
            r1x,r2x,c1x,c2x=struct.unpack_from('<HHHH',d,i2); i2+=8
            rngs.append(f"{colL(c1x)}{r1x+1}:{colL(c2x)}{r2x+1}")
        print(f"     ranges({n}): {rngs}")
