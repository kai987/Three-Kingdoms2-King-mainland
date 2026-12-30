// Only local pigment selection changes. Preserve the common brush phase,
// road/gate reservation, sunny slope and wet-edge shader of the base atlas.
const float vacant=foot.freeLand;
const float alluvium=band(valleys,x,y)*ramp(215.f+90*pp+65*large,26.f,-depth)
                      *ramp(145,30,flank)*ramp(1970,720,height);
const float grove=unit(1.15f*band(woods,x,y)+band(mangrove,x,y)*.34f);
const float brush=band(thorn,x,y);
const float saline=band(salt,x,y)*ramp(136,28,flank);
if((grove>0||brush>0||alluvium>0||saline>0)&&vacant>0){
    float clumps=ramp(-.36f,.32f,pp*.52f+v*.81f+.4f*large+.32f*a+face*.3f);
    float mixin=max(grove,max(brush,alluvium));
    if(mixin>0){
        RGB crown=paint.pair(SAL,GLADE,unit(.54f+v+pp*.6f));
        RGB grass=paint(MEADOW);
        float lum=.34f*grass.r+.56f*grass.g+.1f*grass.b;
        RGB ochre=mix(grass,RGB{lum+13,lum-5,lum-47},.43f);
        RGB shrubs=mix(ochre,crown,unit(.10f+clumps*.72f+ridge*.26f));
        if(alluvium>0)shrubs=join(shrubs,paint.pair(WILLOW,GLADE,clumps),alluvium*.90f);
        if(grove>0)shrubs=join(shrubs,cover.stand(paint,clumps),grove);
        land=join(land,shrubs,mixin*ramp(440,132,rough)*(1-alpine));
    }
    if(saline>0){
        float tide=unit(.28f-large*.65f+pp*.51f+v*.27f-.42f*ridge);
        float crust=grain*10+v*13+a*10+b*10+pp*16;
        float pools=ramp(.54f,.79f,tide+.09f*a+.06f*b);
        RGB flat=mix(RGB{224,213,179},RGB{152,174,151},tide)+crust;
        flat=mix(flat,RGB{107,150,141}+crust,pools*.77f);
        RGB hummock=paint(MEADOW);
        flat=mix(flat,hummock,.10f+.5f*ramp(.11f,.51f,pp*.65f+v+a*.4f));
        land=join(land,flat,saline);
    }
}
