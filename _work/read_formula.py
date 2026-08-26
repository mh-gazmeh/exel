import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_CELL, FMLA_TYPE_SHARED

fn = sys.argv[1]
buf = workbook_stream(fn)
bk = xlrd.open_workbook(fn)   # parses globals so bk has externsheet/supbook info
print("biff_version", bk.biff_version)

# locate List sheet substream
target_sheet = None
for off,rt,ln,d in records(buf):
    if rt==0x0085:
        pos,=struct.unpack_from('<I',d,0)
        vt=d[4]; cch=d[6]; flags=d[7]; s=d[8:8+cch*(2 if flags&1 else 1)]
        nm=s.decode('utf-16-le') if flags&1 else s.decode('latin-1')
        if nm=='List': target_sheet=(nm,pos)
    if rt==0x000A and target_sheet: break
nm,pos = target_sheet
end=None
i=pos
while i+4<=len(buf):
    rt,ln=struct.unpack_from('<HH',buf,i)
    if rt==0x000A: end=i+4+ln; break
    i+=4+ln
print("sheet",nm,"pos",pos,"end",end)

it = records(buf,pos,end)
pending=None
out=[]
for off,rt,ln,d in it:
    if rt==0x003C:
        if pending: pending=(pending[0],pending[1],pending[2]+d); continue
    if pending: out.append(pending)
    pending=(off,rt,d)
out.append(pending)

n=0
for off,rt,d in out:
    if rt!=0x0006: continue
    rowx,colx,xf,res,flags = struct.unpack_from('<HHH8sH', d, 0)
    fmlalen, = struct.unpack_from('<H', d, 20)
    toks = d[22:22+fmlalen]
    try:
        txt = decompile_formula(bk, toks, fmlalen, FMLA_TYPE_CELL, browx=rowx, bcolx=colx, r1c1=0)
    except Exception as e:
        txt = f"<decompile error {e}>"
    n+=1
    if n<=6 or rowx in (2,3) :
        print(f"FORMULA @off={off} r{rowx+1}c{colx+1} flags={flags:#x} -> {txt}")
    if n==6: break
print("total formulas scanned(partial)", n)
