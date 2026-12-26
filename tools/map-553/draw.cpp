#define FOUR_SEASONS
#include "atlas.h"
#include <chrono>
#include <cstdlib>

void panel(int n){
    int i=n%14-2, j=n/14-2;
    string key="/eqc-"+to_string(i)+"-"+to_string(j)+".rgb";
    vector<U8> output[3];
    for(auto& buf:output)buf.resize((TW+2)*(TH+2)*3);
    auto start=chrono::steady_clock::now();
    int cursor=0;
    for(int y=j*TH-1;y<=(j+1)*TH;y++)for(int x=i*TW-1;x<=(i+1)*TW;x++){
        RGB year[4];
        landscape(x,y,nullptr,year);
        for(int k=0;k<3;k++){
            const RGB c=year[k==2?3:k];
            auto p=output[k].data()+cursor;
            p[0]=channel(c.r);p[1]=channel(c.g);p[2]=channel(c.b);
        }
        cursor+=3;
    }
    int k=0;
    for(string dir:{"spring","summer","winter"}){
        string file="build/m553/"+dir+key;
        FILE* f=fopen((file+".part").c_str(),"wb");
        const auto& buf=output[k++];
        if(!f||fwrite(buf.data(),1,buf.size(),f)!=buf.size()||fclose(f)||rename((file+".part").c_str(),file.c_str()))exit(1);
    }
    fprintf(stderr,"%d %d %d %.2fs\n",n,i,j,chrono::duration<double>(chrono::steady_clock::now()-start).count());
}
int main(int argc,char** argv){
    for(int i=0;i<paints+3;i++)
        art[i]=field<U8>(string(i<paints?"build/m50w/":"build/m506/")+to_string(i)+".rgb",1536*1024*3);
    vector<int> order;
    for(int i=1;i<argc;i++){
        int n=stoi(argv[i]);
        if(n<0||n>=196)return 2;
        order.push_back(n);
    }
    atomic<size_t> cursor{0};
    vector<thread> workers;
    int count=getenv("MAP_JOBS")?clamp(atoi(getenv("MAP_JOBS")),1,2):1;
    for(int i=0;i<count;i++)workers.emplace_back([&]{
        for(size_t p=cursor++;p<order.size();p=cursor++)panel(order[p]);
    });
    for(auto& w:workers)w.join();
}
