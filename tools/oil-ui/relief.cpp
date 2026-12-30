// A continuous, terrain-directed oil layer on the immutable GIS survey.
#include <cmath>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <memory>
#include <random>
#include <stdexcept>
#include <vector>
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
    // Paint one continuous surface in world coordinates. A stroke's light
    // follows the local relief, never an independently scaled landscape stamp.
    // Average the land colours over a small footprint for the underpainting.
    std::vector<Byte> bank(W*H,1), paint(W*H*4);
    std::vector<float> angle(W*H);
    std::array<int,6> counts{};
    auto channel=[](float n){return Byte(std::clamp(n+.5f,0.f,255.f));};
    auto elevation=[&](int x,int y){return int(dem[std::clamp(y,0,H-1)*W+std::clamp(x,0,W-1)]);};
    for(int y=1;y<H-1;y++)for(int x=1;x<W-1;x++){
        int p=y*W+x;
        bank[p]=water[p]==1;
        for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++)bank[p]|=water[p+j*W+i]!=water[p];
        if(bank[p])continue;
        float red=0,green=0,blue=0;
        for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
            const Byte* c=rgb.get()+((y*3/2+j)*w+x*3/2+i)*3;
            red+=c[0]/9.f; green+=c[1]/9.f; blue+=c[2]/9.f;
        }
        Byte* dest=&paint[p*4];
        if(water[p]==2){
            // Long horizontal reflections. The survey mask, never colour,
            // decides where the water ends.
            float glint=.6f*sin(x*.007+y*.017)+.48f*sin(x*.004-y*.035);
            float light=std::clamp((green-68.f)*.56f+glint*6,-12.f,38.f);
            dest[0]=channel(29+light*.83f);dest[1]=channel(76+light);
            dest[2]=channel(86+light*.84f);dest[3]=222;counts[4]++;
            angle[p]=glint*.09f;
            continue;
        }
        float gx=0,gy=0;
        for(int span:{1,3,8}){
            float weight=span==1?.42f:span==3?.37f:.21f;
            gx+=weight*(elevation(x+span,y)-elevation(x-span,y));
            gy+=weight*(elevation(x,y+span)-elevation(x,y-span));
        }
        float rise=hypot(gx,gy);
        float light=(gx*.73f+gy*.68f)/hypot(190.f,rise);
        angle[p]=rise>65 ? atan2(gy,gx) : .18f+.42f*sin(y*.033+x*.018)+.17f*cos(x*.052);
        int kind=dem[p]>4400?5:rise>230?0:green>red+5?1:
                 (rise<65&&dem[p]<750&&red>green&&green>100&&red-green<20?3:2);
        counts[kind]++;
        // A warm sun-facing ridge and cool shadow, with local ochre,
        // sage, umber and slate chosen by vegetation and elevation.
        float tint=std::clamp((red-green+7)/24.f,0.f,1.f);
        float snow=std::clamp((dem[p]-3800)/1300.f,0.f,1.f);
        float field=std::clamp((green-68)/96.f,0.f,1.f);
        float hill=std::clamp(rise/350.f,0.f,1.f);
        float base=field*68+snow*70;
        float r=49+base+54*tint+hill*13+light*77;
        float g=70+base+19*tint+hill*4+light*63;
        float b=49+base*.69f+12*tint+hill*13+snow*43+light*42;
        dest[0]=channel(.42*red+.58*r);
        dest[1]=channel(.42*green+.58*g);
        dest[2]=channel(.42*blue+.58*b);
        dest[3]=194;
    }
    // Broken-colour brush passes: lay broad masses first and smaller
    // tapered accents last. Only sample the immutable underpainting,
    // clipping each stroke to one bank class at every step.
    const auto ground=paint;
    std::mt19937 rng(183);
    for(int radius:{11,5,2})for(int n=0;n<W*H*3/(radius*radius);n++){
        int x=rng()%W,y=rng()%H,p=y*W+x;
        if(bank[p])continue;
        bool sea=water[p]==2;
        float theta=angle[p]+(int(rng()%101)-50)*(sea?.001f:.006f);
        float ux=cos(theta),uy=sin(theta);
        float tint=(int(rng()%99)-49)*(sea?.20f:.36f);
        float width=std::max(.8f,radius*(sea?.16f:.38f));
        int len=radius*(sea?2:1);
        for(int sign:{-1,1})for(int i=(sign>0);i<=len;i++){
            int cx=std::lround(x+sign*i*ux),cy=std::lround(y+sign*i*uy);
            if(cx<0||cx>=W||cy<0||cy>=H||bank[cy*W+cx]||water[cy*W+cx]!=water[p])break;
            float taper=1.f-i*float(i)/(len*len);
            for(int j=-int(width);j<=int(width);j++){
                float amount=(taper-j*j/(width*width))*(sea?.31f:.54f);
                if(amount<=0)continue;
                int a=std::lround(cx-uy*j),b=std::lround(cy+ux*j),q=b*W+a;
                if(a<0||a>=W||b<0||b>=H||bank[q]||water[p]!=water[q])continue;
                for(int c=0;c<3;c++){
                    auto& v=paint[4*q+c];
                    v=channel(v+amount*(ground[4*p+c]+tint+j*1.9f-v));
                }
            }
        }
    }
    // Fragmented near-shore strokes must not form a rectangular grid.
    for(int y=1;y<H-1;y++)for(int x=1;x<W-1;x++){
        int p=y*W+x;
        if(bank[p])continue;
        int neighbours=0;
        for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)neighbours+=!bank[p+i+j*W];
        paint[4*p+3]=paint[4*p+3]*neighbours/9;
    }
    constexpr int width=W,height=H;
    Byte* bytes=nullptr;
    auto n=WebPEncodeRGBA(paint.data(),width,height,width*4,84,&bytes);
    int painted=0;
    auto verify=WebPDecodeRGBA(bytes,n,&w,&h);
    if(!verify || w!=width || h!=height)throw std::runtime_error("output");
    for(int i=0;i<width*height;i++)if(verify[4*i+3]){
        if(bank[i])throw std::runtime_error("paint on bank");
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
        if(water[p]!=(lookup[i]&1)*2)continue;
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
