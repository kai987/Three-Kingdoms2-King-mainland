// Offline landscape renderer. Every lookup, including the one-pixel bleed,
// uses the world pixel centre. No random state or per-tile image adjustment.
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fcntl.h>
#include <string>
#include <sys/mman.h>
#include <sys/stat.h>
#include <thread>
#include <unistd.h>
#include <vector>
using namespace std;
using U8=uint8_t;
constexpr int W=14976,H=14400,TW=2496,TH=2400;
const string out="build/m50w/";
template<class T> const T* field(string path,size_t n=W*H){
    int fd=open(path.c_str(),O_RDONLY);
    struct stat st;
    if(fd<0 || fstat(fd,&st) || size_t(st.st_size)!=sizeof(T)*n){
        fprintf(stderr,"Missing or malformed: %s\n",path.c_str()); exit(1);
    }
    auto p=mmap(nullptr,sizeof(T)*n,PROT_READ,MAP_PRIVATE,fd,0);
    close(fd);
    if(p==MAP_FAILED){perror("mmap");exit(1);}
    return (const T*)p;
}
const auto dem=field<int16_t>("build/m426/height.raw");
const auto span=field<uint16_t>("build/m426/relief.raw");
const auto slope=field<uint16_t>("build/m426/slope.raw");
const auto shape=field<U8>("build/m426/form.raw");
const auto sun=field<U8>("build/m426/shade.raw");
#ifdef FOUR_SEASONS
const auto shore=field<int16_t>("build/m506/shore.raw");
#else
const auto shore=field<int16_t>(out+"shore.raw");
#endif
const auto marsh=field<U8>(out+"marsh.raw");
const auto islet=field<U8>(out+"islet.raw");
constexpr int GW=W/8,GH=H/8;
const auto position=field<float>(out+"ridge.raw",GW*GH);
const auto exposure=field<float>(out+"light.raw",GW*GH);
const auto mass=field<float>(out+"mass.raw",GW*GH);
const auto texture=field<float>(out+"texture.raw",GW*GH);
const auto elevation=field<float>(out+"elevation.raw",GW*GH);
const auto settlement=field<float>(out+"settlement.raw",GW*GH);
constexpr int paints=22;
const U8* art[paints+3];
struct RGB {
    float r,g,b;
    RGB operator*(float k)const{return {r*k,g*k,b*k};}
    RGB operator+(RGB o)const{return {r+o.r,g+o.g,b+o.b};}
    RGB operator+(float t)const{return {r+t,g+t,b+t};}
};
inline float unit(float t){return clamp(t,0.f,1.f);}
inline float s(float t){t=unit(t);return t*t*(3-2*t);}
inline float ramp(float a,float b,float t){return s((t-a)/(b-a));}
template<class T> inline T mix(T a,T b,float t){return a*(1-t)+b*t;}
// Follow the existing ink contours when crossing between paintings.
// A conventional long dissolve doubles rock faces and fades tree crowns.
inline RGB join(RGB a,RGB b,float weight){
    if(weight<=0)return a;
    if(weight>=1)return b;
#ifdef FOUR_SEASONS
    // Carry the local colour under the finer silhouette at a transition.
    float value=clamp(((a.r+a.g)-(b.r+b.g))*.00024f,-.07f,.07f);
    float w=.36f*weight+.64f*ramp(.09f+value,.91f+value,weight);
#else
    float value=((a.r+a.g)-(b.r+b.g))*.00058f;
    float w=ramp(.21f+value,.79f+value,weight);
#endif
    return mix(a,b,w);
}
inline float rand2(int x,int y,unsigned seed=0){
    unsigned v=(x*0x6e31da4bu)^(y*0xb5297a4du)^seed;
    v=(v^(v>>16))*0x7feb352du;
    v=(v^(v>>15))*0x846ca68bu;
    return float((v^(v>>16))>>8)*(1.f/16777216);
}
inline float noise(float x,float y){
    int i=int(floorf(x)),j=int(floorf(y));
    float u=s(x-i),v=s(y-j);
    return mix(mix(rand2(i,j),rand2(i+1,j),u),mix(rand2(i,j+1),rand2(i+1,j+1),u),v)-.5f;
}
inline RGB pixel(const U8* a,int k){return {float(a[k]),float(a[k+1]),float(a[k+2])};}
inline float feather(float x,float bound){
    if(x<64)return 4096/(128-x);
    if(x>bound-64)return bound-4096/(128+x-bound);
    return x;
}
inline RGB painted(int id,float x,float y){
    x=feather(x,1535);y=feather(y,1023);
    int i=int(x),j=int(y),q=(j*1536+i)*3;
    auto a=art[id];float u=x-i,v=y-j;
    return mix(mix(pixel(a,q),pixel(a,q+3),u),mix(pixel(a,q+4608),pixel(a,q+4611),u),v);
}
// Large non-periodic brush footprints. Distort the support separately from
// the pigment so trees stay upright. Randomise the centre, skew and scale
// of each source window. A feathered edge follows the small-scale relief.
enum Pigment {PLAIN,STEPPE,RICE,WATER,PEAK,SAND,CROP,WOOD,ICE,KARST,MEADOW=13,SPUR,DELTA,FAN,WILLOW,PLATEAU,GROVE,GLADE,SAL};
struct Brush {
    float x,y,px,py,dx,dy,wx,wy,fold,drift;
    int i,j;
    Brush(float x,float y,float patch,float scatter,float fine,float ridge,float face):x(x),y(y){
        dx=patch*138+scatter*60+fine*18;
        dy=92*noise((x+301)/188,(y+55)/127)+42*noise(y/48,x/32)-fine*15;
        // Smoothed contour displacement is continuous through the support
        // boundaries. The painted relief bends with the valley it belongs to.
        fold=13*ridge+14*noise((x+486)/89,(y-51)/73)+6*noise(y/28,x/32);
        drift=9*face+14*noise((y+262)/107,x/76)+5*noise(x/37,y/26);
        px=(x+dx+fold)/382;py=(y+dy+drift)/274;
        i=int(floorf(px));j=int(floorf(py));
#ifdef FOUR_SEASONS
        wx=ramp(.32,.68,px-i);wy=ramp(.32,.68,py-j);
#else
        wx=ramp(.405,.595,px-i);wy=ramp(.405,.595,py-j);
#endif
    }
    void floodplain(){
        // Offset the brush joins from the painted detail. Small variations
        // in the transition contour prevent a rectangular veil across fields.
        float seam=18*noise(x/27,y/19)+9*noise(y/11,x/7);
        px+=seam/382;py-=seam/274;
        i=int(floorf(px));j=int(floorf(py));
#ifdef FOUR_SEASONS
        wx=ramp(.32,.68,px-i);wy=ramp(.32,.68,py-j);
#else
        wx=ramp(.38,.62,px-i);wy=ramp(.38,.62,py-j);
#endif
    }
    RGB stroke(int id,int u,int v)const{
        // The blossom and frost plates share the meadow's placement.
        unsigned k=((id>=paints?GLADE:id)+1)*230671u;
        float a=rand2(u,v,k),b=rand2(u,v,k+1),c=rand2(u,v,k+2),d=rand2(u,v,k+3);
        // A local affine frame per brush, then a continuous low frequency
        // deflection inside that frame. Keep waterways and crowns upright.
        float scale=.84f+.44f*c;
        float tilt=(d-.5f)*(id==WATER?.22f:.68f);
        float skew=(rand2(u,v,k+4)-.5f)*.38f;
        bool low=id==PLAIN||id==RICE||id==GROVE||id==DELTA||id==CROP||id==GLADE||id==SAL||id>=paints;
        if(low){
            // The same shallow, wide view for all floodplains. Resolve smaller
            // parcels in depth without shearing tree trunks or rotating paddies.
            tilt*=.20f;skew*=.26f;
            scale=1.f+.24f*c;
        }
        float ox=x-u*382,oy=y-v*274;
        float cx=321+894*a,cy=249+526*b;
        if(id==PLAIN){
            cx=567+621*a;cy=246+405*b;
            // Two pairs of adjacent field windows caught the same tree clumps
            // in the lower Yangtze. Reframe one brush in each pair. Brush
            // coordinates (not tile coordinates) keep their natural feather.
            if(u==53&&v==33){id=CROP;cx=842;cy=500;}
            if(u==52&&v==32){cx=634;cy=288;}
        }
        if(id==STEPPE){cx=218+460*a;cy=251+381*b;}
        if(id==RICE){cx=343+777*a;cy=245+402*b;}
        float bend=id==WATER?.36f:low?.34f:1.f;
        float xx=cx+scale*ox+tilt*oy+dx*.13f+fold*bend;
        float yy=cy+((low?1.14f:.83f)+(low?.25f:.42f)*rand2(u,v,k+5))*oy+(skew-.51f*tilt)*ox+dy*.11f+drift*bend;
        if(id==ICE||id==PLATEAU){
            // Follow the mountain folds rather than stamping aligned peaks.
            xx+=fold*.84f+oy*(.42f*rand2(u,v,k+6)-.21f);
            yy+=drift*.75f+fold*.34f;
        }
        if(id==SPUR||id==PEAK||id==KARST){
            // Granite strata follow the large-scale ridge field. Vary the
            // apparent dip between spurs without flipping the sun direction.
            float dip=rand2(u,v,k+8)-.5f;
            xx+=fold*.62f+drift*.62f+oy*dip*.29f;
            yy+=drift*.55f-fold*.52f-ox*dip*.24f;
        }
        if(id==RICE||id==GROVE||id==DELTA||id==CROP){
            // Irregular fan-shaped irrigation parcels. Keep individual trees intact.
            xx+=drift*.28f+dy*.06f;
            yy+=fold*.14f+dx*.04f;
        }
        return painted(id,xx,yy);
    }
    RGB row(int id,int v)const{
        if(wx==0)return stroke(id,i,v);
        if(wx==1)return stroke(id,i+1,v);
        return join(stroke(id,i,v),stroke(id,i+1,v),wx);
    }
    RGB operator()(int id)const{
        if(wy==0)return row(id,j);
        if(wy==1)return row(id,j+1);
        return join(row(id,j),row(id,j+1),wy);
    }
    RGB pair(int a,int b,float w)const{
        if(w==0)return (*this)(a);
        if(w==1)return (*this)(b);
        return join((*this)(a),(*this)(b),w);
    }
};
struct Sample {
    int k;
    float u,v;
    Sample(int x,int y){
        float ex=clamp(x*.5f-.25f,0.f,W-1.01f),ey=clamp(y*.5f-.25f,0.f,H-1.01f);
        k=int(ey)*W+int(ex);
        u=ex-int(ex);v=ey-int(ey);
    }
    template<class T> float get(const T* p)const{
        p+=k;
        return mix(mix(float(p[0]),float(p[1]),u),mix(float(p[W]),float(p[W+1]),u),v);
    }
};
float band(const float *src,int x,int y){
    float i=clamp((x+.5f)/16-.5f,0.f,GW-1.01f);
    float j=clamp((y+.5f)/16-.5f,0.f,GH-1.01f);
    auto p=src+int(j)*GW+int(i);
    return mix(mix(p[0],p[1],i-int(i)),mix(p[GW],p[GW+1],i-int(i)),j-int(j));
}
#ifdef FOUR_SEASONS
#include "../map-506/canopy.h"
#include "../map-506/seasons.h"
#endif
struct Region { int x,y,id; };
// The Jiangxia and Ganges pilot river masks remain registered. There is
// no second rectangular landscape over the continuous river/land painting.
const Region pilots[]={{800,10,11}};
inline RGB landscape(int x,int y,float *allocation=nullptr
#ifdef FOUR_SEASONS
    ,RGB *year=nullptr
#endif
){
    Sample g(x,y);
    float z=g.get(dem),dist=g.get(shore)*.25f;
    float pp=noise(x/201.f,y/137.f),v=noise(x/44.f,y/40.f);
    float a=noise(x/12.f,y/8.f),b=noise(x/3.f,y/2.f),grain=rand2(x,y,5)-.5f;
    float large=noise(x/713.f,y/550.f);
    float ridge=band(position,x,y),face=band(exposure,x,y);
    float range=band(mass,x,y);
    Brush paint(x,y,pp,v,a,ridge,face);
    float lat=50-y/480.f,lon=72+x/416.f;
    float w=large*.65f+pp*.36f+v*.21f+a*.075f;
    float climate=lat+w*3.4f;
    float depth=dist+clamp(dist*.27f,-1.f,1.f)*.12f+1.15f*v+.80f*a+.57f*b;
    float height=band(elevation,x,y);
    float altitude=height+.16f*clamp(z-height,-110.f,110.f)+280*w;
#ifdef FOUR_SEASONS
    Canopy cover(x,y,lat,altitude,range,ridge,w);
    float dry=cover.open;
    float south=ramp(28,21,climate);
    float desert=cover.sand*ramp(3060,1730,altitude)*ramp(290,82,range)
                *ramp(.92f,-.08f,ridge+pp*.4f);
#else
    float dry=max(ramp(38,44,climate)*ramp(123,112,lon+w*5),
                  ramp(35,38,climate)*ramp(106,98,lon+w*6));
    float south=ramp(28,21,climate);
    float desert=dry*ramp(2710,1550,altitude)*
        max(ramp(99,92,lon+w*8),ramp(41,43,climate)*ramp(47,45,climate)*ramp(112,101,lon));
    // Open grasslands north of the dry continental basins and rocky
    // highlands should not inherit the orange sand of the basin floor.
    desert*=ramp(48,44.5f,climate)*ramp(290,82,range)*ramp(.92f,-.08f,ridge+pp*.4f);
#endif
    float snowline=altitude+max(0.f,lat-31)*105+342*ridge-127*face+155*pp;
    float snow=ramp(4910,5510,snowline);
    RGB rgb{};
#ifdef FOUR_SEASONS
    constexpr float pool=0;
#else
    float pool=ramp(0,182,g.get(marsh));
#endif
    if(depth<.85f||pool>0){
        float rel=g.get(span),grade=g.get(slope),kind=g.get(shape);
        float flank=band(texture,x,y);
        float rough=flank+.13f*clamp(rel+.7f*grade-flank,-45.f,45.f)
                    +80*w+66*ridge+min(70.f,.28f*range);
        float rocky=ramp(147,364,rough);
#ifdef FOUR_SEASONS
        float alpine=cover.high;
#else
        float alpine=ramp(3180,4160,altitude);
#endif
        float till=ramp(27,31,climate)*ramp(91,102,lon+w*7);
        float wild=ramp(28,143,rough+max(0.f,altitude-520)*.087f+90*large)
                 +ramp(41,48,climate)*.63f;
        // Cultivation follows valleys. Grade and local relief control the
        // transition from foothill orchards to evergreen hills and rock.
        RGB land{};
        float bare=max(dry,alpine);
        if(bare<1){
            float terrace=noise((x+y*.41f)/372,(y-x*.24f)/181);
#ifdef FOUR_SEASONS
            float humid=max(cover.rain,cover.deciduous)*ramp(1700,620,altitude);
#else
            float humid=max(south,ramp(97,90,lon+5*w));
#endif
            // Broad, level alluvium supports contiguous smallholdings.
            // Keep the measured slope and relief ahead of decorative noise.
            float nearest=band(settlement,x,y);
            float level=ramp(76,21,flank)*ramp(190,55,height)*ramp(31,13,nearest+large*5);
            wild*=1-.95f*level;
            if(wild<1){
                Brush plain=paint;
                plain.floodplain();
                // Irregular field boundaries follow low ground and the
                // river terraces, with woodland reaching toward the walls.
                float reach=ramp(33.f,7.f,nearest+7*large+3*ridge);
                float landform=ramp(175.f,48.f,rough)*ramp(1730.f,410.f,altitude);
                float holding=reach*(.42f+.11f*landform+.06f*till)
                             +.46f*terrace+.36f*pp+.21f*v+.08f*a+.195f;
                float crops=mix(ramp(.12f,.78f,holding)*landform,
                    ramp(-.34f,.18f,holding+.12f*pp),level);
                if(allocation&&depth<-12&&landform>.85f&&wild<.15f&&bare<.05f&&pool==0)
                    *allocation=crops;
                if(crops<1){
#ifdef FOUR_SEASONS
                    land=plain.pair(GLADE,SAL,cover.deciduous);
                    float thicket=ramp(.04f,.43f,large*.53f-terrace+pp*.41f+v*.38f);
                    thicket=max(thicket,max(cover.rain*.94f,cover.conifer));
                    if(thicket>0)land=join(land,cover.stand(paint,unit(.5f+pp)),thicket);
#else
                    float tropics=humid*ramp(37,26,climate);
                    land=plain.pair(GLADE,SAL,tropics);
                    // Shelter belts, not a uniform carpet of evergreen trees.
                    float thicket=ramp(.04f,.43f,large*.53f-terrace+pp*.41f+v*.38f);
                    if(thicket>0)land=join(land,paint.pair(WOOD,WILLOW,max(humid,till)),thicket*.84f);
#endif
                }
                if(crops>0){
                    float ripeness=ramp(-.22f,.28f,terrace+.48f*pp+.22f*large);
                    RGB fields=plain.pair(PLAIN,CROP,ripeness*(1-.87f*level));
                    if(humid>0){
                        float delta=ramp(-.20f,.24f,pp+.52f*large-.42f*terrace);
                        RGB rice=plain.pair(RICE,GROVE,delta);
                        if(ripeness>0)rice=join(rice,plain(DELTA),ripeness*.72f);
                        fields=join(fields,rice,humid);
                    }
                    land=join(land,fields,crops);
                }
            }
            if(wild>0){
                float limestone=ramp(32,25,climate)*ramp(96,103,lon+w*6);
                RGB crag=rocky>0?paint.pair(PEAK,KARST,limestone):RGB{};
                float scrub=ramp(43,32,climate)*ramp(.62f,-.34f,ridge+terrace);
                // Sheltered gullies interrupt the exposed rock wherever
                // the regional ridge and the local shaded face turn down.
                float gully=ramp(.14f,-.69f,ridge+.42f*face+pp*.63f+v*.45f);
                float exposed=rocky*(1-.77f*gully*ramp(1430,480,rough));
#ifdef FOUR_SEASONS
                if(exposed<1)crag=join(cover.stand(paint,scrub),crag,exposed);
#else
                if(exposed<1)crag=join(paint.pair(WOOD,WILLOW,scrub),crag,exposed);
#endif
                land=join(land,crag,unit(wild));
            }
        }
        if(bare>0){
            float high=ramp(160,395,rough+65*pp+98*large+42*ridge);
            float knob=ramp(-.22f,.25f,large-pp*.72f+ridge*.3f+face*.24f);
            float saddle=ramp(-.07f,-.64f,ridge+.35f*face+.52f*v);
            high*=1-.55f*saddle;
            RGB arid=paint(MEADOW);
            if(high>0)arid=join(arid,paint.pair(STEPPE,SPUR,knob),high);
            float gravel=ramp(-.03f,.26f,pp+.49f*large+v*.39f-.34f*ridge);
            float sand=max(desert,.54f*gravel*dry*ramp(3150,1350,altitude));
            if(sand>0){
                float dunes=ramp(-.06f,.31f,large*.92f+pp+face*.2f)*desert;
                arid=join(arid,paint.pair(FAN,SAND,dunes),sand*(1-.89f*high));
            }
            arid=arid+RGB{-25,-10,12}*alpine+RGB{-21,-3,8}*((1-desert)*(.45f-large));
            float rock=max(alpine,ramp(2650,3890,altitude))*ramp(32,220,rough+range*.42f);
            if(rock>0)arid=join(arid,paint(PLATEAU),rock);
            land=join(land,arid,bare);
        }
        if(snow>0){
            // Let exposed slopes show broken stone below a coherent cap.
            float cap=snow*ramp(-1.49f,-.12f,ridge+.6f*pp-.19f*face+.34f*v);
            land=join(land,paint(ICE),cap);
        }
        float light=clamp((g.get(sun)-128)*.31f,-26.f,15.f);
        float tpi=ramp(4,5,kind)-2*ramp(5,6,kind);
        float tint=light+tpi*6+grain*6+v*7+pp*10+large*13
                  +face*15+ridge*6;
        // Compensate the loss of local contrast at transitions.
        land=land*1.044f+(-5.f);
        rgb=land+RGB{tint+13*w,tint+2*w,tint*.86f-7*w};
        // Only relief and the bank define riparian vegetation. Road beds,
        // verges and surfaces share the visible scenario path in map-gis.js.
        float soil=unit(1-.81f*dry-alpine);
        float gap=unit(.62f+pp*.88f+v*.85f+a*.36f);
        if(depth<0&&depth>-98&&soil>0){
            float outer=34+v*29+pp*31+a*12+b*7-rough*.025f;
            float green=ramp(max(outer,12.f),4,-depth)*ramp(0,7,-depth+2*a)
                        *soil*gap*ramp(488,105,rough)*(1-pool);
#ifdef FOUR_SEASONS
            if(green>0)rgb=join(rgb,cover.stand(paint,1)+tint,green*.91f);
#else
            if(green>0)rgb=join(rgb,paint(WILLOW)+tint,green*.91f);
#endif
        }
    }
    RGB ground=rgb;
    if(depth>-32){
        float top=0,lit=0;
        if(depth<28){
            float gx=Sample(x+6,y).get(shore)-Sample(x-6,y).get(shore);
            float gy=Sample(x,y+6).get(shore)-Sample(x,y-6).get(shore);
            top=unit(gy/48);lit=unit((-gx-gy)/60);
        }
        float cliff=unit(.08f+.58f*top+.52f*v+a*.55f+.55f*ramp(10,190,g.get(slope)));
        float shelf=s(.44f+south*.2f+v+.8f*a);
        float steep=ramp(14,156,g.get(slope));
        float grass=unit(.42f+v*.82f-pp*.77f+a*.44f-.61f*dry-.6f*steep-snow);
        float edge=clamp(3.f+cliff*7+shelf*11+b*3+a*5+pp*7-grass*3,2.f,27.f);
        if(depth<.85f){
            RGB sand=mix(RGB{185,154,104},RGB{210,175,114},max(south,dry));
            sand=mix(sand,RGB{183,186,180},snow);
            float dark=(.70f+cliff*.23f)*s((depth+edge*.55f+2)/3.2f);
            RGB bank=sand*(1-dark*.70f+lit*.19f)+(44*a+65*b+grain*48+34*v+unit(-depth/edge)*34);
            // Broken sunny ledges, silt shelves and shaded reed beds.
            // Keep the water transition centred on the signed GIS bank.
            float reeds=grass*ramp(-.6f,2.8f,-depth+a*2+b);
            RGB sedge=RGB{111,118,58}*(.76f+.39f*lit)+44*a+68*b+35*grain;
            bank=mix(bank,sedge,reeds);
            if(steep>0&&depth>-edge-2){
                RGB rock=paint.pair(PEAK,SPUR,dry)*(.64f+.4f*lit)+grain*25;
                bank=mix(bank,rock,steep*ramp(0,4,-depth)*.68f);
            }
            float mask=s((depth+edge+2)/4)*(.87f+grain*.21f)*(1-.32f*grass);
            rgb=mix(rgb,bank,mask);
        }
        if(depth>-.85f){
            float shoal=s(1-depth/(11+shelf*12+v*8));
            float gleam=unit(.35f+lit*.49f+v*.43f+b*.3f+pp*.31f);
            float foam=s(1-fabsf(depth-1.25f-a+b)/1.8f)*(.56f+grain*.42f+b*.38f);
            float ripple=noise(x/16.f,y/1.8f)*9+noise(x/55.f,y/6.f)*6;
            float sea=max(ramp(24,234,depth),ramp(0,50,depth)*ramp(0,150,g.get(islet)));
            RGB water=paint(WATER);
            RGB river=water*1.11f+RGB{4+14*max(dry,south),20+10*dry,34-6*dry};
            RGB ocean=water*(.92f-.16f*ramp(0,-2300,z))+RGB{1,16,28}+large*13;
            RGB blue=mix(mix(river,ocean,sea),RGB{100+20*south,151,148},shoal*gleam*.77f);
            blue=blue+(ripple+v*13+a*7-top*shoal*35-cliff*s(1-depth/5)*24)+RGB{129,114,114}*foam;
            float shadow=ramp(13+6*a,0,depth)*grass*(.41f+top*.5f);
            blue=blue*(1-.22f*shadow)+RGB{3,9,0}*(shadow*lit);
            rgb=mix(rgb,blue,s((depth+.85f)/1.70f));
        }
    }
    if(pool>0)rgb=mix(rgb,ground*.94f+RGB{0,6,6},pool*(.83f+.12f*a));
#ifdef FOUR_SEASONS
    if(year)seasons(year,rgb,paint,cover,depth,lat,altitude,dry,range,snow,large,pp,v,a,grain);
#else
    for(auto r:pilots){
        int l=x-r.x*16,t=y-r.y*16;
        int border=min(min(l,1535-l),min(t,1023-t));
        if(border>=0){
            float f=ramp(0,154+v*40+pp*79+a*19,border);
            rgb=mix(rgb,pixel(art[r.id],3*(t*1536+l)),f);
        }
    }
#endif
    return rgb;
}
inline U8 channel(float v){return U8(clamp(v+.5f,0.f,255.f));}
#ifndef FOUR_SEASONS
void tile(int n){
    int i=n%12,j=n/12;
    vector<U8> bytes((TW+2)*(TH+2)*3);
    U8 *p=bytes.data();
    for(int y=j*TH-1;y<=(j+1)*TH;y++)for(int x=i*TW-1;x<=(i+1)*TW;x++){
        RGB c=landscape(x,y);
        *p++=channel(c.r);*p++=channel(c.g);*p++=channel(c.b);
    }
    auto path=out+"raw/eqc-"+to_string(i)+"-"+to_string(j)+".rgb";
    FILE *fp=fopen(path.c_str(),"wb");
    if(!fp||fwrite(bytes.data(),1,bytes.size(),fp)!=bytes.size()||fclose(fp))exit(1);
}
int main(int argc,char** argv){
    for(int i=0;i<paints;i++)art[i]=field<U8>(out+to_string(i)+".rgb",1536*1024*3);
    if(argc==2 && string(argv[1])=="measure"){
        int n[3]={}; double sum[3]={};
        for(int y=8;y<H*2;y+=16)for(int x=8;x<W*2;x+=16){
            float f=-1;
            landscape(x,y,&f);
            if(f<0)continue;
            float distance=band(settlement,x,y);
            int bin=distance<=12?0:distance>=34?2:1;
            n[bin]++;sum[bin]+=f;
        }
        for(int i=0;i<3;i++)printf("Band %d: %d open land samples, cultivation weight %.5f\n",i,n[i],sum[i]/n[i]);
        return n[0]&&n[2]&&sum[0]/n[0]-sum[2]/n[2]>.30 ? 0:1;
    }
    if(argc==2){ tile(atoi(argv[1]));return 0; }
    atomic<int> next{0};
    vector<thread> threads;
    for(int j=0;j<7;j++)threads.emplace_back([&]{
        for(int k=next++;k<144;k=next++)tile(k);
    });
    for(auto &t:threads)t.join();
}
#endif
