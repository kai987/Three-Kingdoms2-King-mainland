// 5.48 supplies the surveyed, unseasoned terrain and crop weights. Paint
// individual field, copse, scree and grass materials at the same world phase.
const float* normals(const string &key){
    return field<float>("build/m553/"+key+".raw",GW*GH);
}
const float* temperatures[]={normals("tavg0"),normals("tavg1"),normals("tavg2")};
const float* rainfall[]={normals("prec0"),normals("prec1"),normals("prec2")};

inline void phenology(RGB* year, RGB base, const Brush& brush, const Canopy& cover,
                      int x, int y, float depth, float ridge, float face,
                      float rough, float ice, float free, float crop, float big,
                      float patch, float leaf, float fine, float grain){
    year[0]=year[1]=year[3]=base;
    if(depth>=0 || ice>=1)return;
    const float land=ramp(0,10,-depth)*(1-ice);
    const float l=.31f*base.r+.57f*base.g+.12f*base.b;
    const float light=ramp(28,197,l), hill=ramp(165,460,rough);
    const float green=ramp(4,41,base.g-base.b)*ramp(-45,18,base.g-base.r);
    const float seed=patch+.56f*leaf+.31f*big+.16f*fine;
    const float forest=unit((1-crop)*free*(1-cover.high)*(1-cover.open)
                     *(.15f+.85f*green)*(1-.68f*hill));
    const float grass=unit((1-cover.sand)*(1-cover.high)*cover.open*(1-hill))*free;
    const float broad=forest*(1-.83f*cover.conifer)*(1-cover.rain);
    const float sheltered=unit(.49f+.53f*leaf+patch+.27f*face-.3f*ridge);
    const float soil=unit(land*(1-hill)*(1-cover.sand));
    const float plants=unit(green+.38f*crop+.35f*grass)*soil;
    const float disturbance=grain*7+fine*9+leaf*11+patch*9;
    Brush plain=brush;
    plain.floodplain();
    for(int k=0;k<3;k++){
        const float t=band(temperatures[k],x,y)+.9f*big+.84f*patch-1.45f*ridge+face;
        const float rain=band(rainfall[k],x,y);
        const float wet=ramp(9,85,rain+seed*13);
        const float heat=ramp(2,15,t), tropic=ramp(15,23,t);
        const float growth=heat*(.20f+.80f*wet);
        RGB ground=base;
        // Monsoonal Asia may green up in December. Dry tropical forests
        // shed leaves when rain recedes, irrespective of calendar hemisphere.
        const float monsoon=tropic*(1-hill)*free*unit(cover.rain+cover.deciduous+cover.evergreen*.32f);
        const float canopy=forest*ramp(.06f,.82f,sheltered*.80f+leaf*.48f+fine*.33f+.17f);
        if(monsoon>.01f){
            const float flush=ramp(35,180,rain);
            RGB grove=brush.pair(SAL,paints+2,flush);
            ground=join(ground,grove+disturbance,canopy*monsoon*(.32f+.57f*flush));
        }
        // Rain-fed grass and irrigated plots retain field boundaries. Change
        // seed rows and stubble in the *field* brush, never over a road.
        if(grass>.01f && growth>.06f){
            RGB meadow=brush(MEADOW)+RGB{-39,12,18}*light;
            ground=join(ground,meadow,grass*growth*ramp(-.43f,.51f,seed+.31f)*.63f);
        }
        if(crop>.01f){
            float growing=unit(heat*(.49f+.51f*wet)+.07f*seed);
            RGB parcels=plain.pair(CROP,RICE,unit(.20f+growing*.61f+.44f*seed));
            float stubble=ramp(13,1,t)*(1-wet*.4f);
            if(stubble>0)parcels=join(parcels,plain(MEADOW),stubble*.74f);
            ground=join(ground,parcels+disturbance,crop*(k==0?.52f:k==1?.64f:.59f));
        }
        const float thirsty=(1-wet)*heat*(1-cover.rain);
        ground=ground+RGB{17,2,-5}*(thirsty*plants*light);
        RGB beforeFlush=ground;
        if(k==0){
            float bud=broad*ramp(3,11,t)*ramp(25,18,t)*ramp(-.29f,.39f,seed+.25f);
            if(bud>.01f){
                RGB blossom=brush(paints);
                float flower=ramp(-4,32,blossom.r-blossom.g)*ramp(92,197,blossom.b);
                ground=join(ground,blossom,unit(bud*(1.02f+flower*2.2f)));
            }
            ground=ground+RGB{-23,16,4}*(plants*heat*(.37f+.63f*wet));
        }else if(k==1){
            float leaves=canopy*growth*(1-cover.conifer);
            if(leaves>.015f){
                RGB summer=brush.pair(GLADE,WILLOW,sheltered);
                ground=join(ground,summer+disturbance,leaves*.82f);
            }
            ground=ground+RGB{-54,1,17}*(plants*(.35f+.65f*growth));
        }
        // Fade out northern summer timing from 10N to the equator. In the
        // Sunda islands the local rain maximum can be December–February.
        if(y>19200){
            const float equatorial=ramp(19200,24000,float(y))*heat;
            const float flush=ramp(42,215,rain+seed*16);
            RGB humid=beforeFlush;
            if(canopy>.015f){
                const RGB grove=brush.pair(SAL,paints+2,flush);
                humid=join(humid,grove+disturbance,canopy*(.28f+.6f*flush));
            }
            humid=humid+RGB{-56,5,17}*(plants*(.14f+.86f*flush));
            ground=mix(ground,humid,equatorial);
        }
        if(k!=1 && t<15){
            float dormancy=ramp(15,1,t)*(1-cover.rain);
            const float fallow=dormancy*(1-.69f*cover.evergreen)*(k==0?.57f:1.f);
            ground=mix(ground,RGB{l+18,l+6,l-13}+disturbance,fallow*(.30f+.48f*green));
            // Frosted copses and broken snow pick out individual hollows.
            // Dry desert floors stay exposed. Glacial relief keeps its rock.
            const float frozen=ramp(3,-5,t+3*seed+2*leaf+(k==0?5.f:0.f));
            float powder=frozen*unit(.39f+.59f*ramp(0,28,rain)+.23f*hill)
                            *(1-.89f*cover.sand)*ramp(17,120,l+fine*25+leaf*23);
            float rimed=unit(broad*(.13f*dormancy+frozen)*ramp(-.47f,.39f,seed+.16f));
            if(rimed>.015f)ground=join(ground,brush(paints+1)+disturbance,rimed);
            float load=unit((l-34)/166);
            RGB drift=RGB{122,145,169}+RGB{121,96,66}*load+disturbance;
            if(hill*frozen>.02f)drift=join(drift,brush(ICE),.69f*hill);
            ground=mix(ground,drift,powder);
        }
        year[k==2?3:k]=mix(base,ground,land);
    }
}
