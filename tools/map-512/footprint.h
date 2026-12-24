// First select the footprint. road and court are distances in output pixels.
// Both surveys use the same signed shore distance and the same apron grid.
constexpr int atlasW=17472,atlasH=16800;
const auto corridors=field<U8>("build/m512/corridors.raw",atlasW*atlasH);
const auto clearings=field<U8>("build/m512/clearings.raw",atlasW*atlasH);
struct Footprint {
    float road,court,access,riparian,freeLand;
    Footprint(int x,int y,float depth,float grade,float pp,float v,float a,float b){
        float u=clamp((x+4992)*.5f-.25f,0.f,atlasW-1.01f);
        float t=clamp((y+4800)*.5f-.25f,0.f,atlasH-1.01f);
        int k=int(t)*atlasW+int(u);u-=int(u);t-=int(t);
        auto sample=[&](const U8* src){
            const auto p=src+k;
            return .5f*mix(mix(float(p[0]),float(p[1]),u),mix(float(p[atlasW]),float(p[atlasW+1]),u),t);
        };
        road=sample(corridors);court=sample(clearings);
        float wobble=5*v+6*a+2.8f*b;
        float roadside=ramp(max(7.f,11+5*pp+wobble),3.8f,road);
        float courtyard=ramp(max(6.f,13+9*pp+wobble),1,court);
        access=max(roadside,courtyard);
        // Valley floors open well before the wet edge. Mountain rivers
        // keep their rock faces, tapering only the lower ledges.
        float plain=ramp(185,22,grade);
        float reach=clamp(32+24*plain+30*pp+28*v+15*a+5*b,22.f,91.f);
        riparian=ramp(reach,8+4*plain,-depth);
        freeLand=1-max(access,riparian);
    }
    // Broken low ground, not another roadway. Fine texture comes from
    // the same dry grass pigment in both projections, shaded by the slope.
    RGB understory(const Brush &paint,float depth,float dry,float snow,
                   float pp,float v,float a,float b,float grain,float tint) const{
        float meadow=ramp(-.53f,.37f,pp*.65f+v*.75f+a*.45f+b*.15f+.09f-.44f*dry);
        float margin=ramp(42,5,-depth);
        float traffic=unit(access*(.61f+.46f*ramp(18,0,court)));
        float soft=unit(margin*(1-traffic*.52f)*(1-.86f*dry));
        RGB straw=paint(MEADOW);
        float fibre=(.43f*straw.r+.47f*straw.g+.1f*straw.b-160)*.58f;
        float grass=unit(meadow*.78f+soft*.33f);
        // Select low alluvial pasture rather than a uniformly coloured halo.
        RGB base=mix(RGB{152,143,61},RGB{78,105,43},grass)+fibre;
        RGB turf=paint.pair(GLADE,SAL,unit(.32f+pp*.75f+v*.4f));
        float value=turf.r*.32f+turf.g*.56f+turf.b*.12f;
        float light=ramp(55,140,value);
        // Low meadow beneath the gate. Only grass tufts and small bushes
        // survive as the verge falls away towards an embankment.
        float verge=unit(1-ramp(0,10,road)*ramp(0,6,court));
        RGB floor=mix(base,turf,.73f+light*.21f-.23f*verge);
        floor=mix(floor,straw,dry*.84f);
        floor=mix(floor,RGB{160,129,68},traffic*.075f);
        floor=mix(floor,RGB{193,201,204},snow);
        float tuft=noise((paint.x+4*a)/3.2f,(paint.y+6*v)/6.2f);
        return floor+(tint*.78f+a*13+b*15+grain*9+tuft*(8+17*grass));
    }
};
