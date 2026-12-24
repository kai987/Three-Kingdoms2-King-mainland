#define FOUR_SEASONS
#include "landscape.h"
void panel(int i,int j){
    vector<U8> bytes((TW+2)*(TH+2)*3);
    U8* p=bytes.data();
    for(int y=j*TH-1;y<=(j+1)*TH;y++)for(int x=i*TW-1;x<=(i+1)*TW;x++){
        RGB c[4];landscape(x,y,nullptr,c);
        *p++=channel(c[2].r);*p++=channel(c[2].g);*p++=channel(c[2].b);
    }
    auto name=out+"eqc-"+to_string(i)+"-"+to_string(j)+".rgb";
    FILE* f=fopen(name.c_str(),"wb");
    if(!f||fwrite(bytes.data(),1,bytes.size(),f)!=bytes.size()||fclose(f))exit(1);
    fprintf(stderr,"%s\n",name.c_str());
}
int main(){
    for(int i=0;i<paints+3;i++)
        art[i]=field<U8>(string(i<paints?"build/m50w/":"build/m506/")+to_string(i)+".rgb",1536*1024*3);
    atomic<int> next{0};vector<thread> workers;
    for(int k=0;k<6;k++)workers.emplace_back([&]{
        for(int m=next++;m<196;m=next++){
            int i=m%14-2,j=m/14-2;
            if(i<0||j<0)panel(i,j);
        }
    });
    for(auto &w:workers)w.join();
}
