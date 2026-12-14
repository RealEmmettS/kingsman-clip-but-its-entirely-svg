// Offline reader for the specific SVG subset in Free Bird - SVG/Frames.
// No source movie, browser, image decoder or network input. Writes BGRA to stdout.
#include <CoreGraphics/CoreGraphics.h>
#include <CommonCrypto/CommonDigest.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

using namespace std;
struct Frame {
  vector<unsigned char> pixels;
  string digest;
  int index=-1;
  long paths=0, contours=0, lines=0, curves=0, size=0;
};

[[noreturn]] void fail(int i,const char *why) {
  fprintf(stderr,"Frame %05d failed: %s\n",i,why);
  exit(2);
}
struct SVG {
  const char *p;
  int i;
  bool has(const char *s) const {return strncmp(p,s,strlen(s))==0;}
  void read(const char *s) {
    if(!has(s)) fail(i,s);
    p+=strlen(s);
  }
  int number() {
    if(*p==' ')++p;
    bool negative=*p=='-'; p+=negative;
    if(*p<'0'||*p>'9')fail(i,"invalid path number");
    int n=0;
    do {n=10*n+(*p++-'0'); if(n>65536)fail(i,"oversized coordinate");}
    while(*p>='0'&&*p<='9');
    return negative?-n:n;
  }
  int rgb() {
    read(" fill=\"#");
    int v=0;
    for(int k=0;k<6;k++){
      char c=*p++;
      if(c>='0'&&c<='9')v=16*v+c-'0';
      else if(c>='a'&&c<='f')v=16*v+10+c-'a';
      else fail(i,"RGB hex expected");
    }
    read("\"");
    return v;
  }
  void paint(CGContextRef c,Frame& f) {
    char head[320];
    snprintf(head,sizeof(head),"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"3840\" height=\"1608\" viewBox=\"0 0 6144 2576\" preserveAspectRatio=\"none\" fill-rule=\"evenodd\"><title>Free Bird / %05d</title><rect width=\"6144\" height=\"2576\"",i);
    read(head);
    auto color=[c](int v){
      CGContextSetRGBFillColor(c,(v>>16)/255.,((v>>8)&255)/255.,(v&255)/255.,1);
    };
    color(rgb()); read("/>");
    CGContextSetAlpha(c,1);
    CGContextFillRect(c,CGRectMake(0,0,6144,2576));
    while(has("<path ")){
      read("<path id=\"");
      const char *name=p;
      while((*p>='a'&&*p<='z')||(*p>='0'&&*p<='9')||*p=='-')++p;
      if(p==name)fail(i,"missing identifier");
      read("\"");
      if(strncmp(name,"refine-",7)==0||strncmp(name,"restore-",8)==0||strncmp(name,"fine-",5)==0)CGContextFlush(c);
      color(rgb());
      float opacity=1;
      if(has(" fill-opacity=")){
        read(" fill-opacity=\"0.");
        const char* start=p; int thousandths=number();
        if(p-start!=3||thousandths<0||thousandths>999)fail(i,"invalid opacity");
        opacity=float(thousandths)/1000.f; read("\"");
      }
      CGContextSetAlpha(c,opacity);
      read(" d=\"");
      if(*p!='M')fail(i,"empty geometry");
      CGMutablePathRef path=CGPathCreateMutable();
      while(*p=='M'){
        p++;
        int x=number(),y=number(); const int sx=x,sy=y;
        CGPathMoveToPoint(path,nullptr,x,y);
        char command=0;
        while(*p!='Z'){
          if(*p=='l'||*p=='q')command=*p++;
          if(!command)fail(i,"unsupported path command");
          int u=number(),v=number();
          if(command=='q'){
            int dx=number(),dy=number();
            CGPathAddQuadCurveToPoint(path,nullptr,x+u,y+v,x+dx,y+dy);
            x+=dx;y+=dy;f.curves++;
          }else{
            x+=u;y+=v;CGPathAddLineToPoint(path,nullptr,x,y);f.lines++;
          }
          if(x < -100 || x>6500 || y < -100 || y>3000)fail(i,"point outside work area");
        }
        ++p;
        if(x!=sx||y!=sy)fail(i,"unconnected endpoints");
        CGPathCloseSubpath(path);
        f.contours++;
      }
      read("\"/>");
      CGContextAddPath(c,path);CGContextEOFillPath(c);CGPathRelease(path);
      f.paths++;
    }
    read("</svg>");
    if(*p!=0||!f.paths) fail(i,"invalid end of document");
    CGContextFlush(c);
  }
};
void render(const string& folder,Frame& f,int i,int w,int h) {
  char filename[32];snprintf(filename,sizeof(filename),"/%05d.svg",i);
  if(FILE *in=fopen((folder+filename).c_str(),"rb")){
    fseek(in,0,SEEK_END);long size=ftell(in);rewind(in);
    if(size<250||size>80000000)fail(i,"unexpected file size");
    string data(size,' ');
    if(fread(data.data(),1,size,in)!=size)fail(i,"incomplete SVG");
    fclose(in);
    if(memchr(data.data(),0,size))fail(i,"invalid XML character");
    unsigned char hash[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.data(),CC_LONG(size),hash);
    const char* hex="0123456789abcdef";f.digest.clear();
    for(auto b:hash){f.digest+=hex[b>>4];f.digest+=hex[b&15];}
    f.size=size;f.paths=f.contours=f.lines=f.curves=0;
    f.pixels.resize(size_t(w)*h*4);
    CGColorSpaceRef rgb=CGColorSpaceCreateDeviceRGB();
    auto c=CGBitmapContextCreate(f.pixels.data(),w,h,8,w*4,rgb,uint32_t(kCGBitmapByteOrder32Little)|uint32_t(kCGImageAlphaNoneSkipFirst));
    CGColorSpaceRelease(rgb);
    if(!c)fail(i,"Core Graphics allocation failed");
    CGContextTranslateCTM(c,0,h);
    CGContextScaleCTM(c,float(w)/6144.f,-float(h)/2576.f);
    CGContextSetAllowsAntialiasing(c,true);CGContextSetShouldAntialias(c,true);
    SVG input{data.c_str(),i}; input.paint(c,f);
    CGContextRelease(c);
  }else fail(i,"cannot open SVG");
}
// One process owns one drawing context at a time. No graphics state, color or
// coverage buffers can be shared across simultaneous drawings.
int main(int argc,char**argv){
  if(argc!=7 && !(argc==8 && string(argv[7])=="--portrait")){
    fprintf(stderr,"Usage: svg_worker DIRECTORY MULTIPLIER FIRST COUNT STRIDE AUDIT.csv [--portrait]\n");
    return 1;
  }
  string folder=argv[1];
  int scale=atoi(argv[2]),first=atoi(argv[3]),count=atoi(argv[4]),stride=atoi(argv[5]);
  if((scale!=1&&scale!=2&&scale!=4)||first<0||count<1||count>11023||stride<1||stride>14||
     first>11022-(count-1)*stride)return 2;
  bool portrait=argc==8;
  if(portrait&&scale>2)return 2;
  const int w=(portrait?2160:3840)*scale,h=(portrait?904:1608)*scale;
  FILE* report=fopen(argv[6],"wb");if(!report)return 2;
  fprintf(report,"frame,bytes,paths,contours,line_segments,quadratic_curves,sha256,bgra_sha256\n");
  Frame f;
  for(int seq=0;seq<count;seq++){
    int i=first+seq*stride;
    render(folder,f,i,w,h);
    // Quartz leaves the unused alpha byte unspecified. Canonicalize that byte
    // so the full surface can be compared between passes and worker counts.
    for(size_t k=3;k<f.pixels.size();k+=4) f.pixels[k]=255;
    unsigned char sum[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(f.pixels.data(),CC_LONG(f.pixels.size()),sum);
    if(fwrite(f.pixels.data(),1,f.pixels.size(),stdout)!=f.pixels.size())fail(i,"output write error");
    fprintf(report,"%d,%ld,%ld,%ld,%ld,%ld,%s,",i,f.size,f.paths,f.contours,f.lines,f.curves,f.digest.c_str());
    for(auto b:sum)fprintf(report,"%02x",int(b));
    fputc('\n',report);
    if(fflush(report)||fflush(stdout))fail(i,"failed to flush frame");
  }
  return fclose(report);
}
