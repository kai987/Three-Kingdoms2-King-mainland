// Feed just the dated cuts to the same world-coordinate river and bank
// shader as the surrounding atlas. The physical survey remains read-only.
float channelShore(int x,int y);
#define FOUR_SEASONS
#include "canal-atlas.h"
#include <iostream>

struct Grid {
    int x,y,w,h;
    vector<float> prior,now;
    int at(int a,int b)const{return (b-y)*w+(a-x);}
    void line(float ax,float ay,float bx,float by,vector<float>& field){
        const float dx=bx-ax,dy=by-ay,length=dx*dx+dy*dy;
        if(!length)return;
        int startX=max(x,int(floor(min(ax,bx)-56))),endX=min(x+w,int(ceil(max(ax,bx)+56)));
        int startY=max(y,int(floor(min(ay,by)-56))),endY=min(y+h,int(ceil(max(ay,by)+56)));
        for(int j=startY;j<endY;j++)for(int i=startX;i<endX;i++){
            float u=i+.5f-ax,v=j+.5f-ay;
            float t=clamp((u*dx+v*dy)/length,0.f,1.f);
            float& depth=field[at(i,j)];
            depth=max(depth,1.85f*8-hypotf(u-t*dx,v-t*dy));
        }
    }
} grid;

// Depth in the atlas is expressed in quarter pixels, positive into water.
float channelShore(int x,int y){
    int k=grid.at(x,y);
    return max(Sample(x,y).get(shore),4*max(grid.prior[k],grid.now[k]));
}

int main(){
    for(int i=0;i<paints+3;i++)
        art[i]=field<U8>(string(i<paints?"build/m50w/":"build/m506/")+to_string(i)+".rgb",1536*1024*3);
    int left,top,width,height,count;
    while(cin>>left>>top>>width>>height>>count){
        // bank lighting uses six-pixel central differences
        grid.x=left-8;grid.y=top-8;grid.w=width+16;grid.h=height+16;
        grid.prior.assign(grid.w*grid.h,-1000.f);
        grid.now=grid.prior;
        for(int i=0;i<count;i++){
            int n;float a,b;
            cin>>n>>a>>b;
            for(int j=1;j<n;j++){
                float c,d;cin>>c>>d;
                grid.line(a*16,b*16,c*16,d*16,i+1==count?grid.now:grid.prior);
                a=c;b=d;
            }
        }
        vector<U8> result[4];
        for(auto& buf:result)buf.resize(width*height*4);
        for(int j=0;j<height;j++)for(int i=0;i<width;i++){
            int x=i+left,y=j+top,k=grid.at(x,y);
            float d=grid.now[k];
            if(d<=-26)continue;
            // Fade the land fringe, not the water. At a confluence the
            // oldest river's interior is already painted on the map.
            float old=max(Sample(x,y).get(shore)*.25f,grid.prior[k]);
            float alpha=ramp(-26,-4,d)*ramp(9,0,old);
            if(!alpha)continue;
            RGB seasons[4];
            landscape(x,y,nullptr,seasons);
            for(int z=0;z<4;z++){
                auto p=result[z].data()+(j*width+i)*4;
                const auto& c=seasons[z];
                p[0]=channel(c.r);p[1]=channel(c.g);p[2]=channel(c.b);p[3]=channel(255*alpha);
            }
        }
        for(auto& buf:result)if(fwrite(buf.data(),1,buf.size(),stdout)!=buf.size())return 1;
    }
    return 0;
}
