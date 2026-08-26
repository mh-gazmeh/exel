import sys, struct, math
sys.path.insert(0,'_work')
from biff import workbook_stream, records
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_SHARED

SRC="اندیکاتور فرم ها.xls"; TGT="اندیکاتور در خواست خرید و پرداخت وجه.xls"
OUT="اندیکاتور در خواست خرید و پرداخت وجه - با شماره نهایی.xls"
CELL={0x00FD,0x027E,0x0203,0x0201,0x0006,0x0204,0x0202,0x00BD,0x00BE}
HDR="شماره نهایی فرم"; COL=2; XF_DATA=91; XF_HDR=66; GROUP=64
LIST_POS=477692; LIST_END=1548889; CELLS_A=482906; CELLS_B=1204688
ERR_NA=0x2A

def rec(rt,p): 
    assert len(p)<=8224, (rt,len(p))
    return struct.pack('<HH',rt,len(p))+p

def seqof(buf,pos,end):
    s=[];p=None
    for off,rt,ln,d in records(buf,pos,end):
        if rt==0x003C:
            if p: p=(p[0],p[1],p[2]+d); continue
        if p: s.append(p)
        p=(off,rt,d)
    s.append(p); return s

buf=bytearray(workbook_stream(TGT))
assert len(buf)==2510421

# ---- master tokens retargeted to $M$2:$N$55 ----
ss=seqof(buf,1296302 if False else LIST_POS,LIST_END)
sb=workbook_stream(SRC)
for off,rt,d in seqof(sb,1296302,2364637):
    if rt==0x04BC:
        tl,=struct.unpack_from('<H',d,8); toks=bytearray(d[10:10+tl]); break
assert toks[34]==0x0a and toks[36]==0x0b
toks[34]=0x0c; toks[36]=0x0d; TOKS=bytes(toks)
bk=xlrd.open_workbook(TGT)
assert decompile_formula(bk,TOKS,66,FMLA_TYPE_SHARED,browx=1,bcolx=2,r1c1=0)==\
       'IF(OR(B2=""),"",VLOOKUP(B2,$M$2:$N$55,2.0,FALSE)&"/"&A2)'

# ---- data ----
twb=xlrd.open_workbook(TGT); sh=twb.sheet_by_name('List')
NROW=sh.nrows
code={}
for r in range(1,55):
    k=str(sh.cell_value(r,12)).strip()
    if k: code[k]=str(sh.cell_value(r,13)).strip()
def num2txt(v):
    f=float(v); return str(int(f)) if f==int(f) else repr(f)
def eval_row(r0):
    b=str(sh.cell_value(r0,1)).strip()
    if b=="": return ('empty',)
    if b not in code: return ('na',)
    a=sh.cell_value(r0,0)
    at=num2txt(a) if sh.cell_type(r0,0)==xlrd.XL_CELL_NUMBER else str(a)
    return ('str', code[b]+"/"+at)

# ---- parse cell section ----
seq=seqof(buf,LIST_POS,LIST_END)
rowrec={}; rowrec_off={}; rowcells={}; blocks=[]; dbinfo=[]; lastcell=None
AUX={0x0207,0x04BC,0x0221,0x0236,0x0237}
order=[]
for off,rt,d in seq:
    if off<CELLS_A or off>=CELLS_B: continue
    if rt==0x0208:
        r,=struct.unpack_from('<H',d,0); rowrec[r]=rec(0x0208,d); order.append(r)
    elif rt in CELL:
        r,c=struct.unpack_from('<HH',d,0)
        if rt in (0x00BD,0x00BE): c=struct.unpack_from('<H',d,2)[0]
        rowcells.setdefault(r,[]).append([c,rec(rt,d)])
        lastcell=r
    elif rt in AUX:
        rowcells[lastcell][-1][1]+=rec(rt,d)
    elif rt==0x00D7:
        n=(len(d)-4)//2; blocks.append(order[-n:]); 
assert sorted(order)==list(range(NROW)), (len(order),NROW)
assert sum(len(b) for b in blocks)==NROW and len(blocks)==289

# ---- rebuild ----
def string_record(text):
    if all(ord(ch)<256 for ch in text):
        return rec(0x0207, struct.pack('<HB',len(text),0)+text.encode('latin-1'))
    e=text.encode('utf-16-le'); return rec(0x0207, struct.pack('<HB',len(text),1)+e)

def label_record(r0,c0,xf,text):
    e=text.encode('utf-16-le')
    return rec(0x0204, struct.pack('<HHHHB',r0,c0,xf,len(text),1)+e)

def formula_record(r0,xf,master_row,res):
    if res[0]=='str':   rb=b'\x00\x00\x00\x00\x00\x00\xff\xff'
    elif res[0]=='empty': rb=b'\x03\x00\x00\x00\x00\x00\xff\xff'
    else:               rb=bytes([0x02,ERR_NA,0,0,0,0,0xff,0xff])
    payload=struct.pack('<HHH',r0,COL,xf)+rb+struct.pack('<H',0x0008)+b'\x00'*4+\
            struct.pack('<H',5)+struct.pack('<BHH',0x01,master_row,COL)
    return rec(0x0006,payload)

stats={'str':0,'empty':0,'na':0}; removed_blank=0; split_mulblank=0
out=bytearray(); cursor=CELLS_A
for bi,block in enumerate(blocks):
    base=cursor
    for i,r in enumerate(block): rowrec_off[r]=base+20*i
    assert all(len(rowrec[r])==20 for r in block), set(len(rowrec[r]) for r in block)
    out+=b''.join(rowrec[r] for r in block); cursor+=20*len(block)
    firstcell={}
    for r in block:
        rb=bytearray()
        if r==0: rb+=label_record(0,COL,XF_HDR,HDR)
        else:
            master=1+((r-1)//GROUP)*GROUP
            res=eval_row(r); stats[res[0]]+=1
            rb+=formula_record(r,XF_DATA,master-0,res)
            if (r-1)%GROUP==0:
                g_last=min(r+GROUP-1, NROW-1)
                payload=struct.pack('<HHBBBBH',r,g_last,COL,COL,0,g_last-r+1,len(TOKS))+TOKS
                rb+=rec(0x04BC,payload)
            if res[0]=='str': rb+=string_record(res[1])
        for c,blob in sorted(rowcells.get(r,[])):
            rt,=struct.unpack_from('<H',blob,0); d=blob[4:]
            if c==COL and rt not in (0x00BD,0x00BE):
                removed_blank+=1; continue
            if rt==0x00BE:
                c1=struct.unpack_from('<H',d,2)[0]; c2=struct.unpack_from('<H',d,len(d)-2)[0]
                if c1<=COL<=c2:
                    split_mulblank+=1
                    for k in range(c1,c2+1):
                        if k==COL: continue
                        xf=struct.unpack_from('<H',d,4+2*(k-c1))[0]
                        rb+=rec(0x0201,struct.pack('<HHH',r,k,xf))
                    continue
            rb+=blob
        if rb: firstcell[r]=cursor
        out+=bytes(rb); cursor+=len(rb)
    db=cursor
    ents=[rowrec_off[block[-1]]-rowrec_off[block[0]]]
    for i in range(1,len(block)): ents.append(firstcell[block[i]]-firstcell[block[i-1]])
    payload=struct.pack('<I',db-rowrec_off[block[0]])+b''.join(struct.pack('<H',e) for e in ents)
    out+=rec(0x00D7,payload); cursor+=8+len(payload)

print("rows filled:",stats,"| dropped col-C BLANKs:",removed_blank,"| MULBLANK split:",split_mulblank)
new_wb=bytearray(buf[:CELLS_A])+out+buf[CELLS_B:]
delta=len(new_wb)-len(buf)
print(f"cell section {CELLS_B-CELLS_A} -> {len(out)}  (delta {delta:+d}); workbook {len(buf)} -> {len(new_wb)}")

# ---- fix Chart1 BOUNDSHEET absolute position ----
new_chart1=CELLS_A+len(bytes(out))+(LIST_END-CELLS_B)
for off,rt,ln,d in records(bytes(new_wb[:CELLS_A])):
    if rt==0x0085:
        cch=d[6]; fl=d[7]; nm=d[8:8+cch].decode('latin-1')
        if nm=='Chart1':
            old,=struct.unpack_from('<I',d,0)
            struct.pack_into('<I',new_wb,off+4,new_chart1)
            print(f"Chart1 BOUNDSHEET @globals+{off}: {old} -> {new_chart1}")
open('_work/newworkbook.bin','wb').write(bytes(new_wb))
print("wrote _work/newworkbook.bin")
