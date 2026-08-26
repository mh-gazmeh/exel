import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
from ole import CFB
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_SHARED, FMLA_TYPE_CELL
OUT="اندیکاتور در خواست خرید و پرداخت وجه - با شماره نهایی.xls"
buf=workbook_stream(OUT)
print(f"Workbook stream: {len(buf)} bytes")
# 1) walk globals, check BOUNDSHEET -> BOF
sheets=[]
for off,rt,ln,d in records(buf):
    if rt==0x0085:
        p,=struct.unpack_from('<I',d,0); cch=d[6]; fl=d[7]
        nm=d[8:8+cch*(2 if fl&1 else 1)].decode('utf-16-le' if fl&1 else 'latin-1')
        sheets.append((nm,p))
    if rt==0x000A: break
for nm,p in sheets:
    rt,ln=struct.unpack_from('<HH',buf,p)
    print(f"  BOUNDSHEET {nm!r} -> off {p}: record 0x{rt:04X} len={ln} {'OK(BOF)' if rt==0x0809 else 'BAD'}")
# 2) walk every substream fully, confirm exact framing
def bounds(p):
    i=p
    while i+4<=len(buf):
        rt,ln=struct.unpack_from('<HH',buf,i)
        if i+4+ln>len(buf): return None
        if rt==0x000A: return i+4+ln
        i+=4+ln
    return None
e1=bounds(sheets[0][1]); e2=bounds(sheets[1][1])
print(f"  substream1 ends {e1} == sheet2 pos {sheets[1][1]}: {e1==sheets[1][1]}")
print(f"  substream2 ends {e2} == stream len {len(buf)}: {e2==len(buf)}")
# 3) DBCELL chain integrity on List sheet
LISTPOS=sheets[0][1]; LISTEND=e1
CELL={0x00FD,0x027E,0x0203,0x0201,0x0006,0x0204,0x0202,0x00BD,0x00BE}
seq=[];p=None
for off,rt,ln,d in records(buf,LISTPOS,LISTEND):
    if rt==0x003C:
        if p: p=(p[0],p[1],p[2]+d); continue
    if p: seq.append(p)
    p=(off,rt,d)
seq.append(p)
rowrec={}; firstcell={}; order=[]
for off,rt,d in seq:
    if rt==0x000A: break
    if rt==0x0208:
        r,=struct.unpack_from('<H',d,0); rowrec[r]=off; order.append((off,r))
    elif rt in CELL:
        r,=struct.unpack_from('<H',d,0); firstcell.setdefault(r,off)
nd=0; badf=0; bade0=0; bader=0; k=0; rowscov=0
for off,rt,d in seq:
    if rt!=0x00D7: continue
    nd+=1; f0,=struct.unpack_from('<I',d,0); n=(len(d)-4)//2
    ents=[struct.unpack_from('<H',d,4+2*i)[0] for i in range(n)]
    blk=[r for o,r in order[k:k+n]]; k+=n; rowscov+=n
    if off-rowrec[blk[0]]!=f0: badf+=1
    if ents[0]!=rowrec[blk[-1]]-rowrec[blk[0]]: bade0+=1
    if any(ents[i]!=firstcell[blk[i]]-firstcell[blk[i-1]] for i in range(1,n)): bader+=1
print(f"  DBCELL: {nd} records covering {rowscov}/{len(rowrec)} rows | field0 bad={badf} ent0 bad={bade0} entN bad={bader}")
# 4) formulas
nf=0; nshr=0; cform=0; samples=[]
for i,(off,rt,d) in enumerate(seq):
    if rt==0x0006:
        nf+=1; r,c=struct.unpack_from('<HH',d,0)
        if c==2: cform+=1
        if i+1<len(seq) and seq[i+1][1]==0x04BC: nshr+=1
    if rt==0x0207: pass
print(f"  FORMULA records={nf} (col C={cform}), SHRFMLA={nshr}")
for target in (1,2,5,3943,9223):
    for i,(off,rt,d) in enumerate(seq):
        if rt==0x0006:
            r,c=struct.unpack_from('<HH',d,0)
            if c==2 and r==target:
                tl,=struct.unpack_from('<H',d,20); tok=d[22:22+tl]
                master=struct.unpack_from('<BHH',tok,0)[1] if tok[0]==1 else None
                # find SHRFMLA for this master
                txt=None
                for off2,rt2,d2 in seq:
                    if rt2==0x04BC:
                        r1,r2=struct.unpack_from('<HH',d2,0)
                        if r1==master:
                            t2,=struct.unpack_from('<H',d2,8); txt=decompile_formula(buf and xlrd.open_workbook(OUT), d2[10:10+t2], t2, FMLA_TYPE_SHARED, browx=r1,bcolx=2,r1c1=0); break
                print(f"    C{r+1}: tExp master row={master+1} -> {txt}")
                break
