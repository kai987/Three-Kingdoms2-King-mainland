// Offline mip level for the 156 x 150 survey grid. libwebp 1.6.0.
#include <webp/decode.h>
#include <webp/encode.h>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <iterator>
#include <vector>
using Bytes = std::vector<unsigned char>;

static Bytes read(const char* path) {
    std::ifstream file(path, std::ios::binary);
    return Bytes(std::istreambuf_iterator<char>(file), {});
}
static Bytes rgb(const Bytes& webp, int w, int h) {
    int width, height;
    Bytes pixels(3*w*h);
    if (!WebPGetInfo(webp.data(),webp.size(),&width,&height) || width!=w || height!=h ||
        !WebPDecodeRGBInto(webp.data(),webp.size(),pixels.data(),pixels.size(),3*w))
        throw std::runtime_error("invalid WebP or dimensions");
    return pixels;
}
int main(int argc, char** argv) {
    if (argc!=4) return 1;
    constexpr int W=1250,H=1202,source=2*W-2;
    auto input=rgb(read(argv[1]),source,2*H-2);
    Bytes target(W*H*3);
    // The original has a one-pixel gutter. Average pairs starting at
    // source pixel 1, never shift the interior by half a pixel. Retain
    // the one exterior sample on each side for the overlap.
    for (int y=0;y<H;y++) for (int x=0;x<W;x++) {
        int l=std::max(0,x*2-1), r=std::min(source-1,x*2);
        int t=std::max(0,y*2-1)*source, b=std::min(2*H-3,y*2)*source;
        for (int k=0;k<3;k++)
            target[3*(y*W+x)+k]=(input[3*(t+l)+k]+input[3*(b+l)+k]+
                                    input[3*(t+r)+k]+input[3*(b+r)+k]+2)/4;
    }
    if (std::string(argv[3])=="build") {
        uint8_t* data=nullptr;
        size_t size=WebPEncodeRGB(target.data(),W,H,3*W,85,&data);
        if (!size) return 2;
        std::ofstream file(argv[2],std::ios::binary);
        file.write(reinterpret_cast<char*>(data),size);
        WebPFree(data);
        file.close(); if (file.fail()) return 3;
    }
    auto result=rgb(read(argv[2]),W,H);
    double sum=0;
    for (size_t i=0;i<target.size();i++) {
        int diff=result[i]-target[i];
        sum+=diff*diff;
    }
    std::cout << (sum ? 10*std::log10(255.*255*target.size()/sum) : 100.) << '\n';
}
