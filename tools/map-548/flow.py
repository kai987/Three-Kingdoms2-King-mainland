"""Build a spatial index of HydroRIVERS reaches without loading continental frames."""
from pathlib import Path
from zipfile import ZipFile
import hashlib, struct, subprocess
import numpy as np

work=Path('build/m548')
hashes={
    'as':'29780b0a75f90024f22e7e2029e5e3045f7325cda0528db65c5cc4c864b98525',
    'si':'ea7432be3b350f3e83f22750de33fd765ae61b2e1847c525175939b06ff1cb15',
    'eu':'500da7d36ceee0aa4c82dd625f5c53d80ba2f7ac14ad022cd3a6601bf55068e5',
    'au':'538c87868636c63cb3933b121ab4da07577c67ba73ed3b06f39e7770da9542f4',
}

def extract(region,digest):
    path=work/('asia.zip' if region=='as' else region+'.zip')
    name='HydroRIVERS_v10_'+region
    if not path.exists():
        subprocess.run(['curl','-fsSL','--retry','3','https://data.hydrosheds.org/file/HydroRIVERS/'+name+'_shp.zip','-o',str(path)],check=True)
    with path.open('rb') as src:
        assert hashlib.file_digest(src,'sha256').hexdigest()==digest
    # Fixed-length DBF columns and SHX offsets avoid constructing millions of
    # unused minor geometries. Only the local, derived width profiles ship.
    with ZipFile(path) as z:
        key=name+'_shp/'+name+'.'
        db=z.read(key+'dbf')
        count,header,stride=struct.unpack_from('<IHH',db,4)
        def column(name):
            offset=1
            for t in range(32,header-1,32):
                size=db[t+16]
                if db[t:t+11].split(b'\0')[0].decode()==name:
                    return np.ndarray((count,),dtype='S'+str(size),buffer=db,offset=header+offset,strides=(stride,))
                offset+=size
            raise KeyError(name)
        area=column('UPLAND_SKM').astype('f')
        flow=column('DIS_AV_CMS').astype('f')
        terminal=np.flatnonzero((area>=10000)&(column('NEXT_DOWN').astype('i')==0)&(column('ENDORHEIC').astype('i')==0))
        sel=np.where((area>=700)|(flow>=45))[0]
        idx=np.frombuffer(z.read(key+'shx'),'>i4',offset=100).reshape(-1,2)
        buf=z.read(key+'shp')
        with (work/(region+'-mouths.tsv')).open('w') as f:
            for i in terminal:
                pos=int(idx[i,0])*2+8
                end=pos+int(idx[i,1])*2
                x,y=struct.unpack_from('<dd',buf,end-16)
                if 60<x<144 and -10<y<60:
                    print(int(column('HYRIV_ID')[i]),x,y,area[i],flow[i],sep='\t',file=f)
        out=[]
        for i in sel:
            pos=int(idx[i,0])*2+8
            x0,y0,x1,y1,n,m=struct.unpack_from('<4d2i',buf,pos+4)
            if x1<59 or x0>145 or y1<-11 or y0>61:continue
            xy=np.frombuffer(buf,'<f8',count=m*2,offset=pos+44+n*4).reshape(-1,2)
            result=np.empty((len(xy),4),'f')
            result[:,:2]=xy
            result[:,2]=area[i]
            result[:,3]=max(0,flow[i])
            out.append(result)
        result=np.vstack(out)
        print(region,len(out),result.shape,flush=True)
        return result

if __name__=='__main__':
    work.mkdir(parents=True,exist_ok=True)
    with (work/'flow.bin').open('wb') as out:
        for key,value in hashes.items():
            extract(key,value).tofile(out)
