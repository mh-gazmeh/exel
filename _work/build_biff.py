import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_SHARED

SRC="اندیکاتور فرم ها.xls"; TGT="اندیکاتور در خواست خرید و پرداخت وجه.xls"
CELL={0x00FD,0x027E,0x0203,0x0201,0x0006,0x0204,0x0202,0x00BD,0x00BE}
HDR="شماره نهایی فرم"
COL=2; XF_DATA=91; XF_HDR=66; GROUP=64
LIST_POS=477692; LIST_END=1548889; CELLS_A=482906; CELLS_B=1204688

def seqof(buf,pos,end):
    s=[];p=None
    for off,rt,ln,d in records(buf,pos,end):
        if rt==0x003C:
            if p: p=(p[0],p[1],p[2]+d); continue
        if p: s.append(p)
        p=(off,rt,d)
    s.append(p); return s

def rec(rt,payload): return struct.pack('<HH',rt,len(payload))+payload

# ---------- 1. extract master tokens from source ----------
sb=workbook_stream(SRC); ss=seqof(sb,1296302,2364637)
toks=None
for off,rt,d in ss:
    if rt==0x04BC:
        tl,=struct.unpack_from('<H',d,8); toks=d[10:10+tl]; break
assert toks and len(toks)==66, len(toks)
# retarget $K$2:$L$55 -> $M$2:$N$55
assert toks[34]==0x0a and toks[36]==0x0b, toks.hex(' ')
toks=bytearray(toks); toks[34]=0x0c; toks[36]=0x0d; toks=bytes(toks)
bk=xlrd.open_workbook(TGT)
txt=decompile_formula(bk,toks,66,FMLA_TYPE_SHARED,browx=1,bcolx=2,r1c1=0)
print("master formula ->",txt)
assert txt=='IF(OR(B2=""),"",VLOOKUP(B2,$M$2:$N$55,2.0,FALSE)&"/"&A2)', txt

# ---------- 2. source values for cross-validation ----------
swb=xlrd.open_workbook(SRC); shs=swb.sheet_by_name('List')
src_C={r:shs.cell_value(r,2) for r in range(1,shs.nrows)}

# ---------- 3. target data ----------
twb=xlrd.open_workbook(TGT); sh=twb.sheet_by_name('List')
code={}
for r in range(1,55):
    k=sh.cell_value(r,12); v=sh.cell_value(r,13)
    if str(k).strip(): code[str(k).strip()]=str(v).strip()
print("code table:",code)

def num2txt(v):
    f=float(v)
    if f==int(f): return str(int(f))
    return repr(f)
def eval_row(r0):
    """r0 = 0-based row index. Returns ('str',text) | ('empty',) | ('na',)"""
    b=sh.cell_value(r0,1)
    if str(b).strip()=="": return ('empty',)
    key=str(b).strip()
    if key not in code: return ('na',)
    a=sh.cell_value(r0,0)
    at=num2txt(a) if sh.cell_type(r0,0)==xlrd.XL_CELL_NUMBER else str(a)
    return ('str', code[key]+"/"+at)

# cross-validate against Excel's own computed values in the source (rows 2..3944)
mism=[]; checked=0
for r0 in range(1,3944):
    res=eval_row(r0); mine="" if res[0]!='str' else res[1]
    if res[0]=='na': mine="#N/A"
    theirs=str(src_C.get(r0,""))
    checked+=1
    if mine!=theirs: mism.append((r0+1,mine,theirs,repr(sh.cell_value(r0,1)),repr(shs.cell_value(r0,1))))
print(f"cross-check rows 2..3944: checked={checked} mismatches={len(mism)}")
for m in mism[:6]: print("   ",m)
