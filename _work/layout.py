import sys, struct
sys.path.insert(0,'_work')
from biff import workbook_stream, records
NAMES={0x000A:'EOF',0x0809:'BOF',0x0200:'DIMENSIONS',0x0208:'ROW',0x0006:'FORMULA',0x0207:'STRING',
0x00D7:'DBCELL',0x00FD:'LABELSST',0x027E:'RK',0x00BD:'MULRK',0x0203:'NUMBER',0x0201:'BLANK',
0x00BE:'MULBLANK',0x01BE:'DV',0x01B2:'DVAL',0x005D:'OBJ',0x01B6:'TXO',0x003C:'CONTINUE',
0x007D:'COLINFO',0x00E5:'MERGEDCELLS',0x01B8:'HLINK',0x00EC:'MSODRAWING',0x04BC:'SHRFMLA',
0x0081:'WSBOOL',0x001C:'NOTE',0x00EF:'TXO?',0x0041:'WNDPROTECT',0x0082:'GRIDSET',0x0080:'GUTS',
0x020B:'INDEX',0x0225:'DEFAULTROWHEIGHT',0x0293:'STYLE',0x0867:'EXTPROP/SHEETPROT',0x0862:'CODENAME',
0x023E:'WINDOW2',0x088B:'?',0x00A0:'?',0x0204:'LABEL',0x0009:'?'}
def nm(rt): return NAMES.get(rt,f"0x{rt:04X}")
fn,pos=sys.argv[1],int(sys.argv[2])
buf=workbook_stream(fn)
end=None;i=pos
while i+4<=len(buf):
    rt,ln=struct.unpack_from('<HH',buf,i)
    if rt==0x000A: end=i+4+ln;break
    i+=4+ln
prev=None; run=0; startoff=0
def flush():
    global run,prev,startoff
    if prev is not None:
        print(f"  {startoff:>9}  {nm(prev):<18} x{run}")
for off,rt,ln,d in records(buf,pos,end):
    if prev is None: prev=rt; run=1; startoff=off
    elif rt==prev: run+=1
    else: flush(); prev=rt; run=1; startoff=off
flush()
