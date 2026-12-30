// Continuous fractions in world space. No tile has its own biome or palette.
const auto zone=[](string key){return field<float>("build/m506/"+key+".raw",GW*GH);};
const auto desertZone=zone("arid"),grassZone=zone("steppe"),pineZone=zone("pine"),
           rainZone=zone("moist"),deciduousZone=zone("seasonal"),greenZone=zone("evergreen");
struct Canopy {
    float open,sand,conifer,rain,deciduous,evergreen,high;
    Canopy(int x,int y,float latitude,float altitude,float relief,float ridge,float moisture){
        float arid=band(desertZone,x,y),grass=band(grassZone,x,y);
        open=unit(grass+arid);
        sand=arid*(1-.84f*grass);
        float temperature=latitude+max(0.f,altitude-200)*.0057f;
        float needles=band(pineZone,x,y);
        high=ramp(3190,4100,altitude+max(0.f,latitude-32)*81+ridge*110);
        conifer=max(needles,ramp(36,47,temperature)*ramp(220,1090,altitude+relief*.48f));
        deciduous=band(deciduousZone,x,y);
        rain=band(rainZone,x,y)*(1-deciduous)*ramp(25,20,temperature+moisture);
        evergreen=max(band(greenZone,x,y),conifer);
    }
    RGB stand(const Brush& p,float sheltered)const{
        if(conifer>=1)return p(WOOD);
        if(rain>=1)return p(paints+2);
        RGB foliage=p.pair(GLADE,WILLOW,unit(.35f+.65f*sheltered));
        if(deciduous>0)foliage=join(foliage,p(SAL),deciduous);
        if(rain>0)foliage=join(foliage,p(paints+2),rain);
        if(conifer>0)foliage=join(foliage,p(WOOD),conifer);
        return foliage;
    }
};
