import struct
FATSECT=0xFFFFFFFD; DIFSECT=0xFFFFFFFC; ENDOFCHAIN=0xFFFFFFFE; FREESECT=0xFFFFFFFF
class CFB:
    def __init__(self, path):
        self.data=bytearray(open(path,'rb').read()); self._parse()
    def _parse(self):
        d=self.data; hdr=bytes(d[:512])
        assert hdr[:8]==bytes.fromhex('d0cf11e0a1b11ae1'), "not CFB"
        self.sectshift,=struct.unpack_from('<H',hdr,30)
        self.minishift,=struct.unpack_from('<H',hdr,32)
        self.ss=1<<self.sectshift; self.mss=1<<self.minishift
        self.nfat,=struct.unpack_from('<I',hdr,44)
        self.dirsect,=struct.unpack_from('<I',hdr,48)
        self.cutoff,=struct.unpack_from('<I',hdr,56)
        self.mfatsect,=struct.unpack_from('<I',hdr,60)
        self.nmfat,=struct.unpack_from('<I',hdr,64)
        self.difatsect,=struct.unpack_from('<I',hdr,68)
        self.ndifat,=struct.unpack_from('<I',hdr,72)
        self.difat=list(struct.unpack_from('<109I',hdr,76))
        self.nsect=(len(d)-512)//self.ss
        self.fat=[]
        for fs in self.difat[:self.nfat]:
            if fs in (FREESECT,DIFSECT,FATSECT,ENDOFCHAIN): continue
            base=512+fs*self.ss
            self.fat+=list(struct.unpack_from('<%dI'%self.fatcap, d, base))
        # follow DIFAT chain for extra
        s=self.difatsect; 
        while s not in (ENDOFCHAIN,FREESECT) and self.ndifat:
            base=512+s*self.ss
            ents=list(struct.unpack_from('<%dI'%(self.ss//4-1), d, base))
            for fs in ents:
                if fs in (FREESECT,DIFSECT,FATSECT,ENDOFCHAIN): continue
                b=512+fs*self.ss
                self.fat+=list(struct.unpack_from('<%dI'%self.fatcap,d,b))
            s=ents[-1]
        # directory
        self.dirs=[]; s=self.dirsect
        while s!=ENDOFCHAIN:
            b=512+s*self.ss
            for i in range(self.ss//128):
                e=bytes(d[b+i*128:b+(i+1)*128])
                nlen,=struct.unpack_from('<H',e,64)
                nm=e[:max(0,nlen-2)].decode('utf-16-le') if nlen else ''
                etype=e[66]
                left,right,child=struct.unpack_from('<3I',e,68)
                start,size=struct.unpack_from('<IQ',e,116)
                self.dirs.append(dict(sid=len(self.dirs),name=nm,etype=etype,left=left,right=right,
                                      child=child,start=start,size=size,off=116))
            s=self.fat[s]
    @property
    def fatcap(self): return self.ss//4
    def chain(self,start):
        out=[]; s=start
        while s not in (ENDOFCHAIN,FREESECT):
            out.append(s); s=self.fat[s]
        return out
    def read_stream(self,name):
        e=[x for x in self.dirs if x['name']==name][0]
        ch=self.chain(e['start']); buf=bytearray()
        for s in ch: buf+=self.data[512+s*self.ss:512+(s+1)*self.ss]
        return bytes(buf[:e['size']])
