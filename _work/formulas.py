import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
import xlrd
from xlrd.formula import decompile_formula, FMLA_TYPE_CELL, FMLA_TYPE_SHARED

def colL(c):
    s=''
    c+=1
    while c: c,r=divmod(c-1,26); s=chr(65+r)+s
    return s

fn=sys.argv[1]; want=sys.argv[2] if len(sys.argv)>2 else 'List'
buf=workbook_stream(fn); bk=xlrd.open_workbook(fn)
pos=None
for off,rt,ln,d in records(buf):
    if rt==0x0085:
        p,=struct.unpack_from('<I',d,0); cch=d[6]; fl=d[7]; s=d[8:8+cch*(2 if fl&1 else 1)]
        if s.decode('utf-16-le' if fl&1 else 'latin-1')==want: pos=p
    if rt==0x000A and pos is not None: break
end=None; i=pos
while i+4<=len(buf):
    rt,ln=struct.unpack_from('<HH',buf,i)
    if rt==0x000A: end=i+4+ln; break
    i+=4+ln

seq=[]; pend=None
for off,rt,ln,d in records(buf,pos,end):
    if rt==0x003C:
        if pend: pend=(pend[0],pend[1],pend[2]+d)
        continue
    if pend: seq.append(pend)
    pend=(off,rt,d)
seq.append(pend)

nform=0; nshrf=0
for idx,(off,rt,d) in enumerate(seq):
    if rt==0x0006:
        nform+=1
        rowx,colx,xf,res,flags=struct.unpack_from('<HHH8sH',d,0)
        fmlalen,=struct.unpack_from('<H',d,20)
        nxt = seq[idx+1] if idx+1<len(seq) else (0,0,b'')
        extra=''
        if nxt[1]==0x04BC:  # SHRFMLA
            r1,r2,c1,c2,nf,tl=struct.unpack_from('<HHBBBH',nxt[2],0)
            toks=nxt[2][10:10+tl]
            try:
                t=decompile_formula(bk,toks,tl,FMLA_TYPE_SHARED,browx=r1,bcolx=c1,r1c1=0)
            except Exception as e: t=f"<err {e}>"
            extra=f"  SHRFMLA range={colL(c1)}{r1+1}:{colL(c2)}{r2+1} nfmlas={nf} master->{t}"
        if nform<=15 or extra:
            print(f"FORMULA {colL(colx)}{rowx+1} flags={flags:#x}{extra}")
    if rt==0x04BC: nshrf+=1
print(f"-- sheet {want}: FORMULA={nform} SHRFMLA={nshrf}")
