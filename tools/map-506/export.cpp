// Stream the registered RGB scanlines to cjpeg. Drop the two shared gutters
// once per tile and avoid a multi-gigabyte canvas or a second WebP pass.
#include <array>
#include <cstdio>
#include <string>
int main(int argc,char** argv) {
    if(argc!=2) return 2;
    constexpr int w=2496,h=2400;
    std::printf("P6\n%d %d\n255\n",w*12,h*12);
    std::array<unsigned char,(w+2)*3> row;
    for(int y=0;y<12;++y) {
        std::array<FILE*,12> src;
        for(int x=0;x<12;++x) {
            auto p=std::string(argv[1])+"/eqc-"+std::to_string(x)+"-"+std::to_string(y)+".rgb";
            src[x]=std::fopen(p.c_str(),"rb");
            if(!src[x]||std::fseek(src[x],row.size(),SEEK_SET))return 1;
        }
        for(int i=0;i<h;++i)for(FILE* f:src) {
            if(std::fread(row.data(),1,row.size(),f)!=row.size())return 1;
            if(std::fwrite(row.data()+3,1,w*3,stdout)!=w*3)return 1;
        }
        for(FILE* f:src)std::fclose(f);
    }
    return std::fflush(stdout)!=0;
}
