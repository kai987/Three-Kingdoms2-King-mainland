// Generate sampled GIS levels without shifting the registered interior.
#include <webp/decode.h>
#include <webp/encode.h>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>
using Bytes=std::vector<uint8_t>;

static Bytes decode(const std::string& path,int w,int h){
    std::ifstream file(path,std::ios::binary);
    Bytes buf(std::istreambuf_iterator<char>(file),{}),rgb(3*w*h);
    int x,y;
    if(!WebPGetInfo(buf.data(),buf.size(),&x,&y)||x!=w||y!=h||
       !WebPDecodeRGBInto(buf.data(),buf.size(),rgb.data(),rgb.size(),3*w))
        throw std::runtime_error("Bad GIS image "+path);
    return rgb;
}

// Intersection length in integer subpixels. Gutters keep exactly the
// exterior sample in the normal direction, filtered along the tangent.
struct Tap { int index, weight; };
static std::vector<std::vector<Tap>> axis(int n,int den,int num,int gutter){
    int count=n*num/den;
    if(n*num%den || num>den)throw std::runtime_error("Invalid scale");
    std::vector<std::vector<Tap>> table(count+2*gutter);
    if(gutter){table.front()={{0,den}};table.back()={{n+1,den}};}
    for(int j=0;j<count;++j){
        int a=j*den,b=a+den;
        for(int i=a/num;i*num<b;++i)
            table[j+gutter].push_back({i+gutter,std::min(b,(i+1)*num)-std::max(a,i*num)});
    }
    return table;
}
static Bytes sample(const Bytes& src,int w,int h,int den,int num,int gutter){
    auto xs=axis(w,den,num,gutter),ys=axis(h,den,num,gutter);
    int width=xs.size(),stride=3*(w+2*gutter);
    Bytes result(3*width*ys.size());
    std::vector<int> row(stride);
    auto out=result.begin();
    for(const auto& y:ys){
        std::fill(row.begin(),row.end(),0);
        for(auto t:y){
            const auto p=&src[stride*t.index];
            for(int k=0;k<stride;k++)row[k]+=p[k]*t.weight;
        }
        for(const auto& x:xs){
            int rgb[3]={};
            for(auto t:x)for(int k=0;k<3;++k)rgb[k]+=row[3*t.index+k]*t.weight;
            for(int value:rgb)*out++=(value+den*den/2)/(den*den);
        }
    }
    return result;
}
int main(int argc,char** argv){
    if(argc!=8)return 1;
    int w=std::stoi(argv[4]),h=std::stoi(argv[5]),den=std::stoi(argv[6]),gutter=std::stoi(argv[7]);
    auto src=decode(argv[2],w+2*gutter,h+2*gutter);
    for(int num:{den==16?4:1,den==16?6:2,den==16?12:4}){
        int width=w*num/den+2*gutter,height=h*num/den+2*gutter;
        auto img=sample(src,w,h,den,num,gutter);
        std::string name=argv[3];
        name.replace(name.find("{level}"),7,std::to_string(num));
        if(std::string(argv[1])=="build"){
            uint8_t* data=nullptr;
            size_t size=WebPEncodeRGB(img.data(),width,height,3*width,84,&data);
            if(!size)return 2;
            std::ofstream file(name,std::ios::binary);
            file.write(reinterpret_cast<char*>(data),size);
            WebPFree(data);
            file.close();if(file.fail())return 3;
        }
        auto check=decode(name,width,height);
        double err=0;
        for(size_t i=0;i<check.size();++i){
            int delta=img[i]-check[i];err+=delta*delta;
        }
        std::cout<<num<<' '<<width<<' '<<height<<' '<<(err?10*std::log10(255.*255*img.size()/err):100.)<<'\n';
    }
}
