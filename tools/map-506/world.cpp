#define FOUR_SEASONS
#include "../map-500-world/paint.cpp"
const string dest="build/m506/";
const string names[]={"spring","summer","autumn","winter"};
void panel(int n){
    int i=n%12,j=n/12;
    size_t stride=(TW+2)*(TH+2)*3;
    vector<U8> bytes(stride*4);
    U8 *p=bytes.data();
    for(int y=j*TH-1;y<=(j+1)*TH;y++)for(int x=i*TW-1;x<=(i+1)*TW;x++){
        RGB year[4];
        landscape(x,y,nullptr,year);
        for(int q=0;q<4;q++){
            U8* a=p+q*stride;
            a[0]=channel(year[q].r);a[1]=channel(year[q].g);a[2]=channel(year[q].b);
        }
        p+=3;
    }
    for(int q=0;q<4;q++){
        auto path=dest+names[q]+"/raw/eqc-"+to_string(i)+"-"+to_string(j)+".rgb";
        FILE* f=fopen(path.c_str(),"wb");
        if(!f||fwrite(bytes.data()+q*stride,1,stride,f)!=stride||fclose(f))exit(1);
    }
}
int main(int argc,char**argv){
    for(int i=0;i<paints+3;i++)art[i]=field<U8>((i>=paints?dest:out)+to_string(i)+".rgb",1536*1024*3);
    if(argc>1){for(int n=1;n<argc;n++)panel(stoi(argv[n]));return 0;}
    atomic<int> next{0};
    vector<thread> threads;
    for(int j=0;j<7;j++)threads.emplace_back([&]{
        for(int k=next++;k<144;k=next++)panel(k);
    });
    for(auto &t:threads)t.join();
}
