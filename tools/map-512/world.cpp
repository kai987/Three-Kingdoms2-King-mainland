#define FOUR_SEASONS
#include SURVEY
#include <cstdlib>
#include <chrono>
void panel(int n){
    int i=n%14-2,j=n/14-2;
    auto path="build/m512/raw/eqc-"+to_string(i)+"-"+to_string(j)+".rgb";
    vector<U8> bytes((TW+2)*(TH+2)*3);
    auto p=bytes.data();
    auto begin=chrono::steady_clock::now();
    for(int y=j*TH-1;y<=(j+1)*TH;y++)for(int x=i*TW-1;x<=(i+1)*TW;x++){
        RGB year[4];
        landscape(x,y,nullptr,year);
        *p++=channel(year[2].r);*p++=channel(year[2].g);*p++=channel(year[2].b);
    }
    FILE* f=fopen((path+".part").c_str(),"wb");
    if(!f||fwrite(bytes.data(),1,bytes.size(),f)!=bytes.size()||fclose(f)||rename((path+".part").c_str(),path.c_str()))exit(1);
    fprintf(stderr,"%d %d %d %.2fs\n",n,i,j,chrono::duration<double>(chrono::steady_clock::now()-begin).count());
}
int main(int argc,char**argv){
    for(int i=0;i<paints+3;i++)
        art[i]=field<U8>(string(i<paints?"build/m50w/":"build/m506/")+to_string(i)+".rgb",1536*1024*3);
    vector<int> work;
    for(int k=1;k<argc;k++){
        int n=atoi(argv[k]);
        if(n<0||n>=196||((n/14<2||n%14<2)!=(W==17472)))return 2;
        work.push_back(n);
    }
    atomic<size_t> next{0};
    vector<thread> jobs;
    for(int k=0;k<7;k++)jobs.emplace_back([&]{
        for(size_t p=next++;p<work.size();p=next++)panel(work[p]);
    });
    for(auto &j:jobs)j.join();
}
