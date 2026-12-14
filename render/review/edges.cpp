#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <vector>
#include <thread>
#include <mutex>
#include <atomic>
#include <cstddef>
#include <cstdlib>
#include <array>
#include "tone.h"
using namespace std;
constexpr int W=1536,H=644,N=W*H;
struct G{float x,y,m;};
struct Test { int strong=0,match=0,onpixel=0,gaps=0,span=0,cx=0,cy=0; double energy=0,unmatched=0;};
struct Worker{
 vector<unsigned short> in=vector<unsigned short>(N);
 vector<unsigned char> out=vector<unsigned char>(N), gap=vector<unsigned char>(N);
 vector<G> a=vector<G>(N),b=vector<G>(N);
 vector<float> l=vector<float>(N);
 vector<int> marked,queue;
 void gradient(vector<G>&g){
   float *v=l.data();
   for(int i=W+1;i<N-W-1;i++){
    float u=v[i+W+1]-v[i-W-1],s=v[i-W+1]-v[i+W-1];
    float x=(u+s+2*(v[i+1]-v[i-1]))*.25f, y=(u-s+2*(v[i+W]-v[i-W]))*.25f;
    g[i]={x,y,x*x+y*y};
   }
 }
 static bool matches(const G&u,const G&v){
   float d=u.x*v.x+u.y*v.y;
   return d>=u.m*.5f && d*d>=.70f*u.m*v.m;
 }
 Test check(const vector<G>&a,const vector<G>&b){
   Test z;marked.clear();
   constexpr int neighbor[8]={1,-1,W,-W,W-1,W+1,-W-1,-W+1};
   for(int y=3;y<H-3;y++)for(int i=y*W+3;i<(y+1)*W-3;i++){
     G g=a[i];
     if(g.m<24*24)continue;
     float ax=fabsf(g.x),ay=fabsf(g.y);
     int d=ax>ay*2.4142f?1:ay>ax*2.4142f?W:g.y*g.x>0?W+1:W-1;
     if(g.m<a[i+d].m||g.m<=a[i-d].m)continue;
     int e=d==1?W:d==W?1:d==W+1?W-1:W+1;
     if(!matches(g,a[i+e])&&!matches(g,a[i-e]))continue;
     z.strong++;z.energy+=sqrtf(g.m);
     if(matches(g,b[i])){z.onpixel++;z.match++;continue;}
     bool near=false;
     for(int k:neighbor)if(matches(g,b[i+k])){near=true;break;}
     if(near)z.match++;
     else{gap[i]=1;marked.push_back(i);z.unmatched+=sqrtf(g.m);}
   }
   for(int p:marked)if(gap[p]){
     queue.clear();queue.push_back(p);gap[p]=0;
     int x0=p%W,x1=x0,y0=p/W,y1=y0;
     for(size_t j=0;j<queue.size();j++){
       auto t=queue[j];int x=t%W,y=t/W;
       x0=min(x0,x);x1=max(x1,x);y0=min(y0,y);y1=max(y1,y);
       for(int k:neighbor)if(gap[t+k]){gap[t+k]=0;queue.push_back(t+k);}
     }
     int sz=1+max(x1-x0,y1-y0);if(sz>=8)z.gaps++;
     if(sz>z.span){z.span=sz;z.cx=(x1+x0)/2;z.cy=(y1+y0)/2;}
   }
   return z;
 }
};
int main(int argc,char **argv){
 FILE*orig=fopen(argv[1],"rb"),*mov=fopen(argv[2],"rb");
 if(!orig||!mov)return 1;
 const int n=atoi(argv[3]);
 vector<array<Test,2>> scores(n);float tone[1024]{};
 for(int i=0;i<1024;i++){auto c=TONE[i][0];tone[i]=clamp(.2126f*c[0]+.7152f*c[1]+.0722f*c[2],0.f,255.f);}
 mutex lock;int next=0;vector<thread> workers;
 printf("frame,source_edges,matching_edges,matching_in_place,matched_contrast,source_gaps_8,largest_gap,x,y,render_edges,supported_edges,render_gaps_8,largest_extra,extra_x,extra_y\n");
 for(int z=0;z<6;z++)workers.emplace_back([&]{
   Worker w;
   while(true){
    int k;
    {lock_guard guard(lock);if(next>=n)return;k=next++;
     if(fread(w.in.data(),2,N,orig)!=N||fread(w.out.data(),1,N,mov)!=N){fprintf(stderr,"Read error at %d\n",k);exit(3);}
     if(k%500==0)fprintf(stderr,"%d\n",k);
    }
    for(int i=0;i<N;i++)w.l[i]=tone[w.in[i]];
    w.gradient(w.a);
    for(int i=0;i<N;i++)w.l[i]=(w.out[i]-16)*(255.f/219);
    w.gradient(w.b);
    scores[k][0]=w.check(w.a,w.b);scores[k][1]=w.check(w.b,w.a);
   }
 });
 for(auto&t:workers)t.join();
 for(int k=0;k<n;k++){
   auto [a,b]=scores[k];printf("%d,%d,%d,%d,%.7f,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",k,a.strong,a.match,a.onpixel,1-a.unmatched/max(a.energy,.001),a.gaps,a.span,a.cx,a.cy,b.strong,b.match,b.gaps,b.span,b.cx,b.cy);
 }
 fprintf(stderr,"Checked %d frame pairs.\n",n);
}
