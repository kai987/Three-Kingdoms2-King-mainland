    // Wet edge. Work in the local bank normal so light, shoals and
    // reflections follow every bend, including vertical reaches and bays.
    if(depth>-45){
        float top=0,lit=0,gx=0,gy=0;
        if(depth<46){
            gx=Sample(x+6,y).get(shore)-Sample(x-6,y).get(shore);
            gy=Sample(x,y+6).get(shore)-Sample(x,y-6).get(shore);
            top=unit(gy/48);
            lit=unit((-gx-gy+12)/68);
        }
        float steep=ramp(37,205,g.get(slope));
        float slack=unit(.56f+.67f*pp+.52f*v+.38f*a-.33f*steep);
        float reef=unit(.29f+steep*.66f+v*.54f-pp*.51f+a*.28f);
        float edge=clamp(7+slack*11+v*9+pp*5+b*4+a*6+4*top,4.f,32.f);
        float green=unit(.64f+.72f*v-.78f*pp+a*.46f-.86f*dry-.56f*steep-snow);
        float coverEdge=green*(1-foot.access*.95f);
        float shoal=ramp(11+20*slack+9*v,0,depth);
        float ripple=noise(x/16.f,y/1.8f)*9+noise(x/55.f,y/6.f)*6;
        float grassNoise=noise((x+5*v)/2.75f,(y+2*b)/7.1f);
        float strands=ramp(.02f,.32f,grassNoise+.23f*b+.25f*a);
        if(depth<1.25f){
            float d=-depth;
            float toe=ramp(edge+6,edge*.34f,d+2*b);
            float mud=ramp(edge*.79f+2,-1,d+1.7f*b+a);
            RGB silt=mix(RGB{154,123,75},RGB{192,165,109},slack);
            RGB shale=mix(RGB{88,77,62},RGB{157,137,106},lit);
            RGB bank=mix(silt,shale,reef);
            float ledge=noise(x/8.f,(y+2*v+3*depth)/3.f);
            bank=bank+(grain*31+42*b+31*a+20*v+ledge*(20+72*reef));
            float damp=ramp(6+6*slack,0,d+1.6f*a);
            bank=bank*(1-.36f*damp-.16f*top+.10f*lit);
            float sedge=coverEdge*unit(.47f+strands+.4f*a)*ramp(.2f,5,d+3*strands);
            RGB stems=mix(RGB{57,78,34},RGB{161,155,63},strands)+32*a+27*b+30*grain;
            bank=mix(bank,stems,sedge);
            bank=mix(bank,RGB{203,205,194},snow*.68f);
            rgb=mix(rgb,bank,toe*(.52f+.48f*mud));
        }
        if(depth>-1.25f){
            RGB water=paint(WATER);
            float sea=max(ramp(24,234,depth),ramp(0,50,depth)*ramp(0,150,g.get(islet)));
            RGB river=water*1.11f+RGB{4+14*max(dry,south),20+10*dry,34-6*dry};
            RGB ocean=water*(.92f-.16f*ramp(0,-2300,z))+RGB{1,16,28}+large*13;
            RGB blue=mix(river,ocean,sea);
            blue=blue+(ripple+13*v+7*a);
            RGB shallows=mix(RGB{47,104,98},RGB{99,153,143},slack)+a*24+b*13+ripple;
            blue=mix(blue,shallows,shoal*(.3f+lit*.3f+slack*.19f));
            float shadow=ramp(6+11*top+6*green+4*a,0,depth);
            blue=blue*(1-shadow*(.22f+.24f*top+.13f*reef));
            // Huai headwaters. A broken shallow shelf inside the measured
            // source pool blends into the same wet polygon downstream.
            float sx=x-1074.84f*16, sy=y-528.f*16;
            if(fabsf(sx)<100&&fabsf(sy)<80){
                float spring=ramp(73,2,hypotf(sx,sy)+12*v+7*a);
                float shoals=unit(spring*(1.12f+v+1.45f*a+b*.65f));
                RGB gravel=RGB{106,124,80}+70*b+42*a+39*grain;
                blue=mix(blue,RGB{71,131,115}+ripple+v*34+21*b,spring*.9f);
                blue=mix(blue,gravel,shoals*ramp(30,0,depth)*.65f);
            }
            float surf=ramp(2.4f,.1f,fabsf(depth-1.85f-a*2.3f+b*1.8f));
            blue=blue+RGB{105,114,103}*(surf*unit(.14f+lit*.36f+v*.84f+b*.8f+grain*.49f));
            rgb=mix(rgb,blue,ramp(-1.25f,1.25f,depth));
        }
    }
