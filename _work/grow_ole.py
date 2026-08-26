import sys, struct, math
sys.path.insert(0,'_work')
from ole import CFB, FATSECT, DIFSECT, ENDOFCHAIN, FREESECT

SRCFILE="اندیکاتور در خواست خرید و پرداخت وجه.xls"
OUTFILE="اندیکاتور در خواست خرید و پرداخت وجه - با شماره نهایی.xls"
newstream=open('_work/newworkbook.bin','rb').read()

c=CFB(SRCFILE)
data=bytearray(c.data); SS=c.ss
wbent=[e for e in c.dirs if e['name']=='Workbook'][0]
old_chain=c.chain(wbent['start'])
old_size=wbent['size']; new_size=len(newstream)
old_nsect=len(old_chain)
new_nsect=math.ceil(new_size/SS)
extra=new_nsect-old_nsect
print(f"Workbook {old_size} -> {new_size} bytes; sectors {old_nsect} -> {new_nsect} (+{extra})")
total0=c.nsect
# solve for extra FAT sectors
extra_fat=0
while True:
    total=total0+extra+extra_fat
    need=math.ceil(total/c.fatcap)
    if need==c.nfat+extra_fat: break
    extra_fat=need-c.nfat
total=total0+extra+extra_fat
print(f"file sectors {total0} -> {total}; FAT sectors {c.nfat} -> {c.nfat+extra_fat} (+{extra_fat})")
data_start=total0; fat_start=total0+extra
assert c.nfat+extra_fat<=109, "would need DIFAT sectors"

# FAT
fat=list(c.fat)+[FREESECT]*(c.fatcap*(c.nfat+extra_fat)-len(c.fat))
assert len(fat)>=total
assert fat[old_chain[-1]]==ENDOFCHAIN
for i in range(extra-1): fat[data_start+i]=data_start+i+1
fat[old_chain[-1]]=data_start
fat[data_start+extra-1]=ENDOFCHAIN
for i in range(extra_fat): fat[fat_start+i]=FATSECT

# write workbook payload
assert len(old_chain)*SS>=min(new_size, len(old_chain)*SS)
pos=0
for s in old_chain:
    chunk=newstream[pos:pos+SS]; pos+=len(chunk)
    data[512+s*SS:512+s*SS+len(chunk)]=chunk
    if len(chunk)<SS: data[512+s*SS+len(chunk):512+(s+1)*SS]=b'\x00'*(SS-len(chunk))
rem=newstream[pos:]
for i in range(extra):
    s=data_start+i; chunk=rem[i*SS:(i+1)*SS]
    chunk=chunk+b'\x00'*(SS-len(chunk))
    data[512+s*SS:512+(s+1)*SS]=chunk
assert pos+len(rem)==new_size

# write FAT sectors
for i in range(c.nfat+extra_fat):
    fs=c.difat[i] if i<c.nfat else fat_start+(i-c.nfat)
    blk=struct.pack('<%dI'%c.fatcap, *fat[i*c.fatcap:(i+1)*c.fatcap])
    data[512+fs*SS:512+(fs+1)*SS]=blk

# header
struct.pack_into('<I',data,44,c.nfat+extra_fat)
difat=[FREESECT]*109
for i in range(c.nfat): difat[i]=c.difat[i]
for i in range(extra_fat): difat[c.nfat+i]=fat_start+i
for i,v in enumerate(difat): struct.pack_into('<I',data,76+4*i,v)

# directory entry size for Workbook
for s in [c.dirsect]:
    pass
# locate the Workbook dir entry slot on disk
s=c.dirsect; found=False
while s!=ENDOFCHAIN and not found:
    b=512+s*SS
    for i in range(SS//128):
        e=b+i*128
        nlen,=struct.unpack_from('<H',data,e+64)
        nm=bytes(data[e:e+max(0,nlen-2)]).decode('utf-16-le') if nlen else ''
        if nm=='Workbook':
            struct.pack_into('<Q',data,e+120,new_size); found=True
            print(f"patched Workbook dir entry size at sector {s} slot {i}")
            break
    s=c.fat[s]
assert found
data=data[:512+total*SS]
open(OUTFILE,'wb').write(bytes(data))
print(f"wrote {OUTFILE}  {len(data)} bytes")
