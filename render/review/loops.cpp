#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <vector>
#include <string>
#include <cstring>
#include <atomic>
#include <thread>
using namespace std;
struct Count{int shapes=0,knots=0,open=0,segments=0;};
const int n=11023;
Count records[n];
int num(const char*&v){
 if(*v==' ')v++;
 int minus=(*v=='-');v+=minus;
 if(*v<'0'||*v>'9'){fprintf(stderr,"Number missing %.12s",v);exit(5);}
 int x=*v++-'0';while(*v>='0'&&*v<='9')x=x*10+(*v++-'0');
 return minus?-x:x;
}
void readAll(const char* dir,int i){
 char name[1024];snprintf(name,sizeof(name),"%s/%05d.svg",dir,i);
 auto f=fopen(name,"rb");if(!f)exit(3);fseek(f,0,SEEK_END);long L=ftell(f);rewind(f);
 string b(L,' ');if(fread(&b[0],1,L,f)!=L)exit(4);fclose(f);
 const char *v=b.c_str();
 Count&z=records[i];
 while((v=strstr(v," d=\""))){
   v+=4;
   while(*v=='M'){
    v++;int startX=num(v),startY=num(v),x=startX,y=startY;
    z.shapes++;char cmd=' ';
    while(*v!='Z'){
     if(*v=='l'||*v=='q')cmd=*v++;
     if(cmd!='l'&&cmd!='q')exit(7);
     int a=num(v),b=num(v),c=num(v),d=num(v);
     if(cmd=='l'){x+=a;y+=b;z.segments++;}
     x+=c;y+=d;z.segments++;z.knots++;
    }
    if(x!=startX||y!=startY)z.open++;
    v++;
   }
   if(*v!='"')exit(6);
 }
}
int main(int argc,char**argv){
 vector<thread> group;atomic<int> next(0);
 for(int i=0;i<6;i++)group.emplace_back([&]{int k;while((k=next++)<n)readAll(argv[1],k);});
 for(auto&t:group)t.join();
 long loops=0,err=0,total=0;
 puts("frame,contours,segments,knots,endpoints_not_coincident");
 for(int i=0;i<n;i++){auto c=records[i];loops+=c.shapes;err+=c.open;total+=c.knots;printf("%d,%d,%d,%d,%d\n",i,c.shapes,c.segments,c.knots,c.open);}
 fprintf(stderr,"%ld contours, %ld knots, %ld mismatched endpoints in %d files\n",loops,total,err,n);
 return err>0;
}
