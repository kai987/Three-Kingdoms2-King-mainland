// One immutable GIS pixel fans out to all four paintings. The shore, crags,
// river courses, crop parcels and far horizon must not drift across months.
inline void seasons(RGB* year, RGB c, const Brush& trees,const Canopy& cover,float depth,float lat,
                    float alt,float dry,float relief,float ice,float big,
                    float patch,float leaf,float fine,float grain){
    const float l=(c.r*.31f+c.g*.57f+c.b*.12f);
    const float shade=ramp(14,142,l);
    const float water=ramp(-1.5f,1.7f,depth);
    const float cool=lat+max(0.f,alt-220)*.00455f+big*1.2f+patch*.74f;
    const float temp=ramp(20,31,cool);
    const float green=ramp(3,50,c.g-c.b)*ramp(-62,8,c.g-c.r);
    const float earth=1-water, colour=earth*(1-ice);
    const float leafage=green*colour*(1-dry)*(1-cover.high);
    const float wheat=ramp(115,212,l)*ramp(-44,26,c.r-c.g);
    const float grove=leafage*(1-.86f*wheat)*ramp(680,165,relief);
    const float river=water*ramp(92,8,depth);
    // Muted local midtones unify clearings, gold fields and dark crowns.
    c=mix(c,RGB{l+1,l+4,l+3},earth*.068f);
    RGB spring=c+RGB{-18,10,12}*leafage+RGB{-28,1,14}*(leafage*wheat);
    spring=spring+RGB{4,6,6}*(earth*(.20f+.8f*shade))+
           RGB{-12,8,6}*(colour*dry*ramp(40,120,l));
    float bloom=grove*(1-cover.conifer)*(1-cover.rain)*temp*ramp(45,36,cool)*ramp(.11f,.65f,patch+.43f*leaf+big*.48f+.23f);
    if(bloom>.01f){
        RGB flowers=trees(paints);
        float pink=ramp(-9,37,flowers.r-flowers.g)*ramp(105,201,flowers.b);
        spring=join(spring,flowers,unit(bloom*(.57f+pink*1.3f)));
    }
    spring=spring+RGB{1,9,7}*water+RGB{1,4,0}*river;
    // Summer keeps golden highlights on paddies but cools the canopy and
    // strengthens blue-green water at the broad coastal shelf.
    RGB summer=c+RGB{-29,1,11}*(leafage*(.53f+.56f*shade))+
              RGB{-28,1,2}*(wheat*leafage)+RGB{-7,6,0}*(dry*colour) +
              RGB{-3,4,9}*water+RGB{1,2,0}*river;
    summer=summer+RGB{1,-4,2}*(earth*(1-shade));
    // Maples group on warm slopes. Keep dark conifers in the same stand.
    float maple=grove*(1-.86f*cover.evergreen)*temp*ramp(.01f,.35f,leaf*.58f+patch*.55f+big*.61f+fine*.19f)*ramp(-2,42,c.r-c.b);
    RGB autumn=c+RGB{6,1,-2}*(colour*shade)+RGB{68,-14,-8}*(maple*(.36f+.64f*shade));
    // Cold winds reach the northern plains. The tropical coast is evergreen.
    float chill=ramp(22,34,cool)*(1-cover.rain);
    float dust=colour*(1-cover.rain)*ramp(29,43,cool+patch*3+big*3+leaf*3)*(.98f-.49f*dry);
    float blanket=unit(dust*ramp(26,129,l+leaf*32+fine*17+grain*13));
    RGB winter=mix(c,RGB{l+14,l+3,l-1},(.12f+.59f*chill)*earth*(1-.45f*cover.evergreen));
    winter=winter+RGB{3,4,9}*earth+RGB{3,6,13}*(water*(.33f+.67f*chill));
    float sun=unit((l-35)/165);
    RGB snow=RGB{143,164,185}+RGB{106,85,63}*sun+leaf*12+fine*8+grain*10;
    winter=mix(winter,snow,blanket);
    float rime=unit(grove*(1-cover.rain)*(.32f*chill+.98f*dust)*ramp(-.51f,.33f,big*.44f+patch*.63f+leaf*.35f+.1f));
    if(rime>.02f)winter=join(winter,trees(paints+1),rime);
    year[0]=spring;year[1]=summer;year[2]=autumn;year[3]=winter;
}
