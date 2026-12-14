#include <CoreGraphics/CoreGraphics.h>
#include <Accelerate/Accelerate.h>
#include <zlib.h>
#include <sys/stat.h>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <mutex>
#include <atomic>
#include <memory>
#include <condition_variable>
#include <chrono>
#include <charconv>
#include <array>
#include <cassert>
using namespace std;
constexpr int W=1536,H=644,N=W*H,P=W+2,T=P*(H+2);
using raw_t=vector<unsigned short>;
using F=vector<float>;
struct V {
 float x,y;
 V operator+(V b)const{return {x+b.x,y+b.y};}
 V operator-(V b)const{return {x-b.x,y-b.y};}
 V operator*(float b)const{return {x*b,y*b};}
 float dot(V b)const{return x*b.x+y*b.y;}
 float cross(V b)const{return x*b.y-y*b.x;}
 float len()const{return dot(*this);}
};
struct G{int a=-1,b=-1;};
struct Curve { int x,y,u,v; };
// Keep the color, opacity and fill together on a single Quartz operation.
// Path tracing can continue independently on the other frames.
static mutex quartzFill;
struct Render {
 int width,height;
 vector<unsigned char> pix;
 CGContextRef ctx=nullptr;
 CGMutablePathRef path=nullptr;
 string xml;
 float alpha=1;int nx=0,ny=0,paintColor=0; long knots=0;
 void num(int i,bool space=true){
   if(space&&i>=0)xml.push_back(' ');
   char b[18];auto z=to_chars(b,b+18,i);xml.append(b,z.ptr);
 }
 Render(int w,int h):width(w),height(h){
   if(width){
    pix.resize(width*height*4);
    auto sp=CGColorSpaceCreateDeviceRGB();
    ctx=CGBitmapContextCreate(pix.data(),width,height,8,width*4,sp,uint32_t(kCGBitmapByteOrder32Little)|uint32_t(kCGImageAlphaNoneSkipFirst));
    CGColorSpaceRelease(sp);
    CGContextTranslateCTM(ctx,0,height);
    CGContextScaleCTM(ctx,float(width)/(4*W),-float(height)/(4*H));
    CGContextSetAllowsAntialiasing(ctx,true);
    CGContextSetShouldAntialias(ctx,true);
   }
   xml.reserve(320000);
 }
 ~Render(){if(ctx)CGContextRelease(ctx);}
 void fill(int c){if(ctx)CGContextSetRGBFillColor(ctx,(c>>16)/255.,((c>>8)&255)/255.,(c&255)/255.,1);}
 void init(int id,int col){
   char head[512];snprintf(head,sizeof(head),"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"3840\" height=\"1608\" viewBox=\"0 0 6144 2576\" preserveAspectRatio=\"none\" fill-rule=\"evenodd\"><title>Free Bird / %05d</title><rect width=\"6144\" height=\"2576\" fill=\"#%06x\"/>",id,col);
   xml.assign(head);knots=0;
   if(ctx){lock_guard guard(quartzFill);CGContextSetAlpha(ctx,1);fill(col);CGContextFillRect(ctx,CGRectMake(0,0,4*W,4*H));CGContextFlush(ctx);}
 }
 void start(int col,const char *layer,float opacity=1){
   alpha=roundf(opacity*1000)/1000.f;
   char tag[200];snprintf(tag,sizeof(tag),"<path id=\"%s\" fill=\"#%06x\" d=\"",layer,col);xml+=tag;
   if(alpha<1){xml.resize(xml.size()-4);snprintf(tag,sizeof(tag)," fill-opacity=\"%.3f\" d=\"",alpha);xml+=tag;}
   if(ctx){path=CGPathCreateMutable();paintColor=col;}
 }
 void end(){
   if(xml.back()=='"'){xml.resize(xml.rfind("<path"));if(ctx)CGPathRelease(path);return;}
   xml+="\"/>";
   if(ctx){
     {lock_guard guard(quartzFill);fill(paintColor);CGContextSetAlpha(ctx,alpha);
      CGContextAddPath(ctx,path);CGContextEOFillPath(ctx);CGContextFlush(ctx);}
     CGPathRelease(path);
   }
 }
 void draw(const vector<V>&v){
   int n=v.size();if(n<3)return;
   auto q=[](float p){return int(roundf(p*4));};
   V mid=(v[n-1]+v[0])*.5f;
   nx=q(mid.x);ny=q(mid.y);xml+='M';num(nx,false);num(ny);
   if(ctx)CGPathMoveToPoint(path,nullptr,nx,ny);
   char last=' ';
   for(int i=0;i<n;i++){
     V a=v[i],b=v[(i+1)%n],p=(a+b)*.5f;
     int x=q(p.x),y=q(p.y),u=q(a.x),z=q(a.y);
     V left=a-v[i==0?n-1:i-1],right=b-a;
     bool corner=left.dot(right)<-.18f*sqrtf(left.len()*right.len()) || (left.dot(right)<.55f*sqrtf(left.len()*right.len()) && min(left.len(),right.len())>130);
     // Keep the curve close to the traced point even on long edges.
     float cross=left.cross(right);
     if(cross*cross>1.38f*(left+right).len())corner=true;
     if(corner){
       xml+='l';num(u-nx,false);num(z-ny);num(x-u);num(y-z);last='l';
       if(ctx){CGPathAddLineToPoint(path,nullptr,u,z);CGPathAddLineToPoint(path,nullptr,x,y);}
     }else{
       bool repeat=last=='q';if(!repeat)xml+='q';
       num(u-nx,repeat);num(z-ny);num(x-nx);num(y-ny);last='q';
       if(ctx)CGPathAddQuadCurveToPoint(path,nullptr,u,z,x,y);
     }
     nx=x;ny=y;
   }
   if(ctx)CGPathCloseSubpath(path);xml+='Z';knots+=n;
 }
};
struct Trace {
 vector<G> g=vector<G>(T*2);
 vector<int> touched;
 vector<V> ring,poly;
 Render &r;
 Trace(Render &o):r(o){touched.reserve(90000);ring.reserve(8000);poly.reserve(4000);}
 void edge(int a,int b){
    if(g[a].a==-1){touched.push_back(a);g[a].a=b;}else g[a].b=b;
    if(g[b].a==-1){touched.push_back(b);g[b].a=a;}else g[b].b=a;
 }
 void reduce(int a,int b,float tol,int depth=0){
    if(b<=a+1||depth>46){poly.push_back(ring[a]);return;}
    V p=ring[a],d=ring[b]-p;
    float len=d.len(),maxd=tol*len;int k=-1;
    for(int i=a+1;i<b;i++){
      V u=ring[i]-p;
      float dot=d.dot(u),e=u.cross(d);
      float ds=dot<0?u.len()*len:dot>len?(u-d).len()*len:e*e;
      if(ds>maxd){maxd=ds;k=i;}
    }
    if(k<0)poly.push_back(p);
    else{reduce(a,k,tol,depth+1);reduce(k,b,tol,depth+1);}
 }
 void trace(F&field,float level,int color,const char *layer,float eps,float areaLimit,float alpha=1){
    r.start(color,layer,alpha);
    touched.clear();
    for(int y=0;y<=H;y++){
      int j=y*P;
      const float *a=field.data()+j,*b=a+P;
      int fl=(a[0]>level)|((b[0]>level)<<3);
      for(int x=0;x<=W;x++){
        if((x&7)==0&&x+8<=W){
          float lo=min(a[x+1],b[x+1]),hi=max(a[x+1],b[x+1]);
          for(int k=2;k<=8;k++){lo=min(lo,min(a[x+k],b[x+k]));hi=max(hi,max(a[x+k],b[x+k]));}
          if((fl==0&&hi<=level)||(fl==9&&lo>level)){x+=7;continue;}
        }
        int z=fl|((a[x+1]>level)<<1)|((b[x+1]>level)<<2);
        fl=((z&2)>>1)|((z&4)<<1);
        if(z==0||z==15)continue;
        int top=2*(j+x),bot=top+2*P,lt=top+1,rt=top+3;
        switch(z){
         case 1:case 14:edge(lt,top);break;
         case 2:case 13:edge(top,rt);break;
         case 3:case 12:edge(lt,rt);break;
         case 4:case 11:edge(rt,bot);break;
         case 6:case 9:edge(top,bot);break;
         case 7:case 8:edge(lt,bot);break;
         case 5:case 10:
           if((z==5)==(a[x]+b[x]+a[x+1]+b[x+1]>level*4)){edge(top,rt);edge(lt,bot);}
           else{edge(lt,top);edge(rt,bot);}
        }
      }
    }
    for(auto first:touched){
      if(g[first].a<0)continue;
      int curr=first,prev=-1;ring.clear();float area=0;
      do{
        int i=curr/2,o=curr&1?P:1;float a=field[i],b=field[i+o];
        float t=(level-a)/(b-a);
        V v={float(i%P)-.5f,float(i/P)-.5f};if(curr&1)v.y+=t;else v.x+=t;
        if(!ring.empty())area+=ring.back().cross(v);
        ring.push_back(v);
        int next=g[curr].a==prev?g[curr].b:g[curr].a;
        g[curr].a=-1;g[curr].b=-1;prev=curr;curr=next;
      }while(curr!=first);
      int n=ring.size();if(n<4)continue;
      area+=ring.back().cross(ring.front());if(fabsf(area)<areaLimit*2)continue;
      int far=1;float dim=0;
      for(int k=1;k<n;k++){float d=(ring[k]-ring.front()).len();if(d>dim){dim=d;far=k;}}
      ring.push_back(ring[0]);poly.clear();
      reduce(0,far,eps*eps);reduce(far,n,eps*eps);r.draw(poly);
    }
    r.end();
 }
};
#include "tone.h"
struct Scores{
 float error=0,hot=0,edge=0,mean=0,ref=0;
};
struct Studio{
 Render r;Trace tracer;
 F l=F(N),m=F(N),coarse=F(N),scratch=F(N),field=F(T,-1000),soft=F(N),swatch=F(T,-1000);
 F chrom[6],target=F(N),delta=F(N),targetY=F(N),actual=F(N),correction=F(T,-1000);
 Scores before,after;int detailPasses=0;
 Studio(int w,int h):r(w,h),tracer(r){for(auto &c:chrom)c.resize(N);}
 void blur(F&src,F&dst,int rad){
   int d=rad*2+1;
   for(int y=0;y<H;y++){
    float *a=&src[y*W],*b=&scratch[y*W];
    float s=0;for(int i=-rad;i<=rad;i++)s+=a[max(0,i)];
    for(int x=0;x<W;x++){b[x]=s/d;s+=a[min(W-1,x+rad+1)]-a[max(0,x-rad)];}
   }
   for(int x=0;x<W;x++)dst[x]=scratch[x]*(rad+1);
   for(int i=1;i<=rad;i++)for(int x=0;x<W;x++)dst[x]+=scratch[i*W+x];
   for(int y=1;y<H;y++){
    int a=min(H-1,y+rad)*W,b=max(0,y-rad-1)*W;
    for(int x=0;x<W;x++)dst[y*W+x]=dst[(y-1)*W+x]+scratch[a+x]-scratch[b+x];
   }
   for(int i=0;i<N;i++)dst[i]/=d;
 }
 void paint(const raw_t&old,const raw_t&img,const raw_t&after,int id){
   auto *a=old.data(),*b=img.data(),*c=after.data();
   for(int i=0;i<N;i++){
    float v=b[i],f=a[i]-v,g=c[i]-v;
    l[i]=v+.275f*(f*max(0.f,1-f*f*.001f)+g*max(0.f,1-g*g*.001f));
   }

   blur(l,m,1);blur(m,soft,1);blur(soft,coarse,3);
   for(int j=0;j<N;j++)soft[j]=m[j]*.66f+soft[j]*.34f;
   for(int i=N;i<N+N/2;i++){
     float v=b[i],f=a[i]-v,g=c[i]-v;
     scratch[i-N]=v-512+.28f*(f*max(0.f,1-f*f*.006f)+g*max(0.f,1-g*g*.006f));
   }
   for(int j=0;j<N/2;j++){
     const int v=j%(W/2),y=j/(W/2)%(H/2);
     int a=j-(v>0),b=j+(v<W/2-1),c=y?-(W/2):0,d=y<H/2-1?W/2:0;
     m[j]=(scratch[a+c]+2*scratch[j+c]+scratch[b+c]+2*(scratch[a]+2*scratch[j]+scratch[b])+scratch[a+d]+2*scratch[j+d]+scratch[b+d])*.0625f;
   }
   for(auto &ch:chrom)fill(ch.begin(),ch.end(),0.f);
   for(int y=0;y<H;y++){
    for(int x=0;x<W;x++){
     int j=(y+1)*P+x+1,i=y*W+x,o=(y/2)*(W/2)+x/2;
     int x1=o+((x%2)?(x!=W-1):-(x!=0)),dy=((y%2)?(y!=H-1):-(y!=0))*(W/2);
     auto interp=[&](int k){return (.5625f*m[o+k]+.1875f*(m[x1+k]+m[o+dy+k])+.0625f*m[x1+dy+k]);};
     float U=interp(0),R=interp(N/4);
     auto &co=TONE[b[i]];float rr[3];
     for(int e=0;e<3;e++)rr[e]=clamp(co[0][e]+U*co[1][e]+R*co[2][e]+U*U*co[3][e]+U*R*co[4][e]+R*R*co[5][e],0.f,253.f);
     float lum=rr[0]*.2126f+rr[1]*.7152f+rr[2]*.0722f;
     targetY[i]=lum;
     int hi=rr[1]>rr[0]?1:0;if(rr[2]>rr[hi])hi=2;
     int lo=rr[1]<rr[0]?1:0;if(rr[2]<rr[lo])lo=2;
     if(hi==lo)lo=(hi+1)%3;
     int mid=3-hi-lo;
     float s1=(rr[hi]-rr[mid])*.96f,s2=(rr[mid]-rr[lo])*.96f;
     chrom[hi][i]=s1/(255.f-s2);
     chrom[lo+3][i]=s2/255.f;
    }
   }
   for(int k=0;k<6;k++) {
      blur(chrom[k],m,2);chrom[k].swap(m);
   }
   for(int i=0;i<N;i++){
     float Y=targetY[i],fine=l[i]-soft[i];
     float scale=clamp((l[i]-120.f)/445.f,.1f,.85f);
     float crisp=clamp(fine*scale,-28.f,28.f);
     float smooth=Y+.26f*crisp;
     float styled=smooth+.18f*scale*clamp(soft[i]-coarse[i],-36.f,36.f);

     float mapped=styled*0.982f+3.0f;
     float grey=mapped;
     for(int k=5;k>=0;k--){
       float amount=min(.82f,chrom[k][i]),color=0;
       switch(k){case 0:color=54;break;case 1:color=182;break;case 2:color=18;break;case 3:color=201;break;case 4:color=73;break;case 5:color=237;break;}
       grey=(grey-color*amount)/(1-amount);
     }
     target[i]=clamp(grey,3.f,250.f);
   }
   blur(target,m,1);
   for(int i=0;i<N;i++){
     field[(i/W+1)*P+i%W+1]=.97f*target[i]+.03f*m[i];
   }
   r.init(id,0x07090e);
   static constexpr int bands[]={9,19,31,44,58,72,87,102,117,132,147,162,177,192,206,218,228,236,244,250};
   char name[50];
   for(int i=1;i<int(size(bands));i++){
     int lev=bands[i];
     int col= (max(0,lev-(lev<60?1:0))<<16) + (lev<<8)+ min(255,lev+int(max(0.f,3.f-lev*.060f)));
     snprintf(name,sizeof(name),"tone-%03d",lev);
     tracer.trace(field,(lev+bands[i-1])*.5f,col,name,.46f,2.35f);
   }
   static constexpr int shades[]={0xff0605,0x05ff04,0x0407ff,0x04ffff,0xff06ff,0xffff04};
   static constexpr float colors[]={0, .033f,.070f,.115f,.165f,.223f,.296f,.376f,.47f,.59f,.73f,.86f};
   for(int k=0;k<6;k++){
     float mx=*max_element(chrom[k].begin(),chrom[k].end());
     if(mx<colors[1]*.5f)continue;
     for(int y=0;y<H;y++)memcpy(swatch.data()+(y+1)*P+1,chrom[k].data()+y*W,W*sizeof(float));
     for(int n=1;n<int(size(colors));n++){
       float lo=colors[n-1],hi=colors[n];
       float t=(hi+lo)*.5f;if(t>mx)break;
       snprintf(name,sizeof(name),"tint-%d-%d",k,n);
       tracer.trace(swatch,t,shades[k],name,.96f,32,(hi-lo)/(1.f-lo));
     }
   }
   detailPasses=0;before=compare();
   detailPasses++;refine(1);this->after=compare();
   if(this->after.hot>.0045||this->after.edge>.097||this->after.error>5.1f){
     detailPasses++;refine(2);this->after=compare();
   }
   if(this->after.edge>.305f || this->after.error>8.f){
     detailPasses++;
     for(int sign:{1,-1}){
       for(int i=0;i<N;i++){
         int j=i+2*(i/W)+P+1;
         correction[j]=sign*delta[i];
       }
       tracer.trace(correction,33.f,sign>0?0xfff7eb:0x100e15,sign>0?"fine-light":"fine-dark",.42f,1.1f,.20f);
     }
     this->after=compare();
   }
   r.xml+="</svg>";
 }
 Scores compare(){
   {lock_guard guard(quartzFill);CGContextFlush(r.ctx);}
   double err=0,high=0,edge=0,edgecount=0,mean=0,ref=0;
   int w=r.width,h=r.height;
   for(int y=0;y<H;y++){
     int yy=min(h-2,int((y+.5f)*(h/float(H))-.5f));
     for(int x=0;x<W;x++){
       int xx=min(w-2,int((x+.5f)*(w/float(W))-.5f)),i=y*W+x;
       auto p=&r.pix[4*(yy*w+xx)];
       auto v=[](const unsigned char*p){return (p[0]*18+p[1]*183+p[2]*55);};
       float got=(v(p)+v(p+4)+v(p+4*w)+v(p+4*w+4))*(1.f/1024.f);
       float a=targetY[i],d=a-got;
       actual[i]=got;delta[i]=d;
       mean+=got;ref+=a;err+=fabsf(d);
       high+=got>232.f&&a<205.f;
     }
   }
   for(int y=2;y<H-2;y++){
    for(int i=y*W+2;i<y*W+W-2;i++){
     float g=abs(targetY[i]-targetY[i+2])+abs(targetY[i]-targetY[i+2*W]);
     if(g<32.f)continue;
     float b=abs(actual[i]-actual[i+2])+abs(actual[i]-actual[i+2*W]);
     edgecount++;edge+=b<g*.48f;
    }
   }
   return {float(err/N),float(high/N),float(edge/max(1.,edgecount)),float(mean/N),float(ref/N)};
 }
 void refine(int pass){
    const char*names[]={"","refine","restore"};
    blur(delta,m,1);
    for(int sign: {1,-1}){
     for(int i=0;i<N;i++){
       int j=i+2*(i/W)+P+1;
       float d=sign*(.90f*delta[i]+.10f*m[i]);
       float lumin=sign>0?255.f-actual[i]:actual[i];
       correction[j]=min(d-3.0f,100.f*d/(lumin+24.f)-4.8f);
     }
     char name[60];
     snprintf(name,sizeof(name),"%s-%s",names[pass],sign>0?"light":"shade");
     tracer.trace(correction,pass==1?2.5f:3.2f,sign>0?0xfff9ed:0x080b11,name,.37f,pass==1?1.85f:1.40f,.095f);
     snprintf(name,sizeof(name),"%s-%s-deep",names[pass],sign>0?"light":"shade");
     tracer.trace(correction,14.f,sign>0?0xfff9ed:0x080b11,name,.38f,1.7f,.16f);
    }
 }
};
struct Job{


 shared_ptr<raw_t> p,f,q;
 vector<unsigned char> out;
 bool ready=false;
 int id=-1;
 long nodes=0,bytes=0; Scores before,after;int passes=0;
};
int main(int argc,char**argv){
 if(argc<6)return 3;
 int count=atoi(argv[1]),w=atoi(argv[2]),h=w==3840?1608:w==1920?804:w==1152?482:0,nt=atoi(argv[3]),start=atoi(argv[4]);
 string folder=argv[5];int M=nt*2+2;
 vector<Job> jobs(M);
 mutex m;condition_variable cv;int offered=0,done=0,nextJob=0;
 auto getframe=[](){
   auto p=make_shared<raw_t>(N*3/2);
   if(fread(p->data(),2,p->size(),stdin)!=p->size()){fprintf(stderr,"Truncated input stream\n");exit(4);}
   return p;
 };
 auto input=thread([&]{
   auto f=getframe(),p=f;
   for(int k=0;k<count;k++){
     auto q=k==count-1?f:getframe();
     {unique_lock lock(m);cv.wait(lock,[&]{return k<done+M;});
       auto &j=jobs[k%M];j.p=p;j.f=f;j.q=q;j.id=k+start;j.ready=false;offered=k+1;
     }cv.notify_all();
     p=f;f=q;
   }
 });
 vector<thread> workers;
 auto tic=chrono::steady_clock::now();
 for(int t=0;t<nt;t++)workers.emplace_back([&]{
   Studio s(w,h);
   for(;;){
     int k;
     {unique_lock lock(m);cv.wait(lock,[&]{return nextJob<offered||nextJob>=count;});if(nextJob>=count)return;k=nextJob++;}
     auto&job=jobs[k%M];
     s.paint(*job.p,*job.f,*job.q,job.id);
     auto &r=s.r;job.before=s.before;job.after=s.after;job.passes=s.detailPasses;
     char fname[200];snprintf(fname,sizeof(fname),"%s/%05d.svg",folder.c_str(),job.id);
     FILE*f=fopen(fname,"wb");if(!f||fwrite(r.xml.data(),1,r.xml.size(),f)!=r.xml.size()||fclose(f))exit(6);
     job.nodes=r.knots;job.bytes=r.xml.size();job.p.reset();job.f.reset();job.q.reset();
     if(h){
       if(job.out.empty())job.out.resize(w*h*4);
       job.out.swap(r.pix);
       CGContextRelease(r.ctx);
       auto sp=CGColorSpaceCreateDeviceRGB();
       r.ctx=CGBitmapContextCreate(r.pix.data(),w,h,8,w*4,sp,uint32_t(kCGBitmapByteOrder32Little)|uint32_t(kCGImageAlphaNoneSkipFirst));CGColorSpaceRelease(sp);
       CGContextTranslateCTM(r.ctx,0,h);CGContextScaleCTM(r.ctx,float(w)/(4*W),-float(h)/(4*H));
       CGContextSetAllowsAntialiasing(r.ctx,true);CGContextSetShouldAntialias(r.ctx,true);
     }
     {lock_guard lock(m);job.ready=true;}cv.notify_all();
   }
 });
 long nodes=0,bytes=0;
 for(int k=0;k<count;k++){
   auto& j=jobs[k%M];
   {unique_lock lock(m);cv.wait(lock,[&]{return j.ready&&j.id==k+start;});}
   if(h&&fwrite(j.out.data(),1,j.out.size(),stdout)!=j.out.size())return 5;
   if(k==0)fprintf(stderr,"frame,passes,before_mae,after_mae,before_excess,after_excess,before_missed,after_missed,reference_luma,svg_luma,nodes,bytes\n");
   fprintf(stderr,"%d,%d,%.5f,%.5f,%.6f,%.6f,%.6f,%.6f,%.4f,%.4f,%ld,%ld\n",j.id,j.passes,j.before.error,j.after.error,j.before.hot,j.after.hot,j.before.edge,j.after.edge,j.after.ref,j.after.mean,j.nodes,j.bytes);
   nodes+=j.nodes;bytes+=j.bytes;
   if((k+1)%100==0||k==count-1||k==19){
    double sec=chrono::duration<double>(chrono::steady_clock::now()-tic).count();
    fprintf(stderr,"# %d/%d  %.2f s  %.2f fps  %.2f MB  %ld knots\n",k+1,count,sec,(k+1)/sec,bytes/1e6,nodes);fflush(stderr);
   }
   {lock_guard lock(m);j.ready=false;done=k+1;}cv.notify_all();
 }
 cv.notify_all();
 for(auto &t:workers)t.join();input.join();return 0;
}
