"""Export only affected sheets; the server inherits all other 4.23 sheets."""
from channels import *
import shutil

def write():
    target=OUT/'national.tif'
    shutil.copyfile(BASE/'national.tif',target)
    # Reuse unchanged compressed elevation bands.
    with rasterio.open(target,'r+') as src:
        for _,win in src.block_windows(6):
            sl=win.toslices()
            if not np.array_equal(wet[sl],oldwet[sl]):src.write(wet[sl],6,window=win)
    for k,(x,y,w,h) in [('overview',[312,0,1248,1200]),*grid()]:
        i,j=ij([x,y])
        arr=wet[i:i+h*8,j:j+w*8]
        if k=='overview':arr=arr[4::8,4::8]
        file=BASE/(k+'.bin')
        raw=gzip.decompress((file if file.exists() else D/file.name).read_bytes())
        target=OUT/(k+'.bin')
        if raw[-arr.size:]!=arr.tobytes():
            before=np.frombuffer(raw[-arr.size:],dtype='u1').reshape(arr.shape)
            pack(OUT/('added-'+target.name),[np.packbits(arr!=before)])
            pack(target,[np.frombuffer(raw[:8*arr.size],dtype='u1'),arr])
            print('updated',k)
        else:
            target.unlink(missing_ok=True)
            (OUT/('added-'+target.name)).unlink(missing_ok=True)
if __name__=='__main__':
    protect(enlarge())
    write()
