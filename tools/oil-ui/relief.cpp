// Bake only the six transparent oil studies. Coordinates are the expanded EQC
// survey at two samples per world unit. Districts and hydrography are immutable.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <memory>
#include <random>
#include <stdexcept>
#include <vector>
#include <png.h>
#include <webp/decode.h>
#include <webp/encode.h>

using Byte = uint8_t;
constexpr int W=4368, H=4200;
template<typename T> std::vector<T> read(const char *path, size_t n=0) {
    std::ifstream f(path,std::ios::binary|std::ios::ate);
    if(!f || (n && f.tellg()!=long(n*sizeof(T)))) throw std::runtime_error(path);
    std::vector<T> v(f.tellg()/sizeof(T));
    f.seekg(0);
    if(!f.read(reinterpret_cast<char*>(v.data()),v.size()*sizeof(T))) throw std::runtime_error(path);
    return v;
}

int main(){
    auto dem=read<int16_t>("build/m507/height.bin",W*H);
    auto water=read<Byte>("build/oil-ui/water.bin",W*H);
    auto source=read<Byte>("game/assets/map-426/expanded.webp");
    int w,h;
    std::unique_ptr<Byte,decltype(&WebPFree)> rgb(WebPDecodeRGB(source.data(),source.size(),&w,&h),WebPFree);
    if(!rgb || w!=6552 || h!=6300) throw std::runtime_error("unexpected overview");
    png_image sheet{};
    sheet.version=PNG_IMAGE_VERSION;
    if(!png_image_begin_read_from_file(&sheet,"art/oil-ui/terrain.png") ||
       sheet.width!=1536 || sheet.height!=1024) throw std::runtime_error("terrain atlas");
    sheet.format=PNG_FORMAT_RGBA;
    std::vector<Byte> art(PNG_IMAGE_SIZE(sheet)),out(W*H*4);
    if(!png_image_finish_read(&sheet,nullptr,art.data(),0,nullptr)) throw std::runtime_error("atlas pixels");
    // Keep one more complete half-unit empty around every transition.
    std::vector<Byte> bank(W*H);
    for(int y=1;y<H-1;y++)for(int x=1;x<W-1;x++){
        int p=y*W+x;
        for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++)
            bank[p]|=water[p]==1 || water[p+j*W+i]!=water[p];
    }
    std::mt19937 rng(183);
    std::array<int,6> counts{};
    // Stagger overlapping studies. The painted overview supplies vegetation
    // colours; never convert barren basins to agricultural land or forests.
    for(int a=12;a<H-12;a+=21)for(int b=12;b<W-12;b+=21){
        int x=b+int(rng()%13)-6, y=a+int(rng()%13)-6, p=y*W+x;
        if(bank[p])continue;
        int low=dem[p],high=low,r=18+rng()%12;
        for(int j=-6;j<=6;j+=2)for(int i=-6;i<=6;i+=2){
            int z=dem[p+j*W+i]; low=std::min(low,z); high=std::max(high,z);
        }
        const Byte* c=rgb.get()+((y*3/2)*w+x*3/2)*3;
        int kind;
        if(water[p]==2)kind=4;
        else if(dem[p]>4400)kind=5;
        else if(high-low>480)kind=0;
        else if(c[1]>c[0]+5 && c[1]>c[2]+8)kind=1;
        else if(c[0]-c[1]>19 || c[1]<c[2]+15 || dem[p]>3300)continue;
        else kind=high-low<100 && dem[p]<750 && c[0]>=c[1] && c[1]>100?3:2;
        counts[kind]++;
        bool flip=rng()%2;
        for(int v=-r;v<=r;v++)for(int u=-r;u<=r;u++){
            int ix=x+u,iy=y+v;
            if(ix<1 || ix>=W-1 || iy<1 || iy>=H-1)continue;
            int q=iy*W+ix;
            if(bank[q] || water[q]!=water[p])continue;
            int d=r*r-u*u-v*v;
            if(d<=0)continue;
            int sx=kind%3*512+256+(flip?-u:u)*255/r;
            int sy=kind/3*512+256+v*255/r;
            const Byte* brush=&art[(sy*1536+sx)*4];
            int alpha=brush[3]*d/(r*r)*(kind==4?35:65)/100;
            if(!alpha)continue;
            Byte* dest=&out[q*4];
            int below=dest[3]*(255-alpha)/255;
            for(int k=0;k<3;k++)dest[k]=(dest[k]*below+brush[k]*alpha)/(below+alpha);
            dest[3]=below+alpha;
        }
    }
    // Resolve the four sub-samples in premultiplied colour, leaving any cell
    // that touches a protected bank entirely transparent. Keep the overview
    // cheap enough for a phone; native survey tiles supply the fine detail.
    constexpr int width=W/2,height=H/2;
    std::vector<Byte> paint(width*height*4);
    for(int y=0;y<height;y++)for(int x=0;x<width;x++){
        int p=y*2*W+x*2, alpha=0, rgbSum[3]={};
        if(bank[p] || bank[p+1] || bank[p+W] || bank[p+W+1])continue;
        for(int i:{p,p+1,p+W,p+W+1}){
            int a=out[i*4+3];
            for(int k=0;k<3;k++)rgbSum[k]+=a*out[i*4+k];
            alpha+=a;
        }
        if(!alpha)continue;
        Byte* dest=&paint[(y*width+x)*4];
        for(int k=0;k<3;k++)dest[k]=rgbSum[k]/alpha;
        dest[3]=std::min(255,(alpha+16)/32*8);
    }
    Byte* bytes=nullptr;
    auto n=WebPEncodeRGBA(paint.data(),width,height,width*4,84,&bytes);
    int painted=0;
    auto verify=WebPDecodeRGBA(bytes,n,&w,&h);
    if(!verify || w!=width || h!=height)throw std::runtime_error("output");
    for(int i=0;i<width*height;i++)if(verify[4*i+3]){
        int p=i/width*2*W+i%width*2;
        if(bank[p] || bank[p+1] || bank[p+W] || bank[p+W+1])throw std::runtime_error("paint on bank");
        painted++;
    }
    WebPFree(verify);
    for(int c:counts){
        if(!c)throw std::runtime_error("missing terrain");
        printf("%d ",c);
    }
    printf("mountain, forest, grass, farm, water, snow. %d painted pixels, 0 bank pixels, %zu bytes\n",painted,n);
    std::ofstream file("game/assets/oil/relief.webp",std::ios::binary);
    file.write(reinterpret_cast<char*>(bytes),n);
    WebPFree(bytes);
    if(!file)throw std::runtime_error("expanded output");
    // The smaller Lambert projection has its own coastal and river mask.
    // Do not import an EQC sample if the two surveys disagree on the bank.
    constexpr int count=1352*1024;
    auto lookup=read<uint32_t>("build/oil-ui/lambert.bin",count);
    std::vector<Byte> local(count*4);
    for(int i=0;i<count;i++){
        if(!lookup[i])continue;
        int p=(lookup[i]>>1)-1;
        if(p<0 || p>=width*height)throw std::runtime_error("projection");
        if(water[p/width*2*W+p%width*2]!=(lookup[i]&1)*2)continue;
        std::copy_n(&paint[p*4],4,&local[i*4]);
    }
    n=WebPEncodeRGBA(local.data(),1352,1024,1352*4,84,&bytes);
    verify=WebPDecodeRGBA(bytes,n,&w,&h);
    if(!verify || w!=1352 || h!=1024)throw std::runtime_error("Lambert output");
    painted=0;
    for(int i=0;i<count;i++)if(verify[i*4+3]){
        if(!lookup[i] || !local[i*4+3])throw std::runtime_error("Lambert bank");
        painted++;
    }
    WebPFree(verify);
    if(!painted)throw std::runtime_error("empty Lambert output");
    printf("Lambert: %d painted pixels, 0 protected pixels, %zu bytes\n",painted,n);
    std::ofstream projected("game/assets/oil/lambert.webp",std::ios::binary);
    projected.write(reinterpret_cast<char*>(bytes),n);
    WebPFree(bytes);
    return !projected;
}
