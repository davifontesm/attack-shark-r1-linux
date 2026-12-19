#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <time.h>
#include <stdlib.h>
static FILE *lf;
static void logf_(void){ if(!lf){ lf=fopen(getenv("R1_HID_LOG")?getenv("R1_HID_LOG"):"hid.log","a"); setvbuf(lf,NULL,_IOLBF,0);} }
static void dump(const char*tag,int fd,unsigned long req,const unsigned char*b,int n,int ret,int err){
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts);
  fprintf(lf,"%ld.%03ld %s fd=%d len=%d ret=%d err=%d :",ts.tv_sec,ts.tv_nsec/1000000,tag,fd,n,ret,err);
  for(int i=0;i<n&&i<130;i++) fprintf(lf," %02x",b[i]); fputc('\n',lf);
}

static unsigned char g_desc[4200]; static int g_desc_len=0, g_orig_len=0;
static int patch_desc(const unsigned char*d,int n,unsigned char*o){
  static const unsigned char pat[]={0x05,0x0b,0x09,0x00,0xa1,0x01};
  for(int i=0;i+6<=n;i++) if(!memcmp(d+i,pat,6)){
    static const unsigned char ins[]={0x15,0x00,0x26,0xff,0x00,0x75,0x08};
    memcpy(o,d,i+6); memcpy(o+i+6,ins,7); memcpy(o+i+13,d+i+6,n-i-6); n+=7;
    for(int k=i+13;k+8<=n;k++){ unsigned char*p=o+k; if(p[0]==0x19&&p[2]==0x29&&p[4]==0x95&&p[6]==0xb1&&p[7]==0x02&&p[5]>1){ p[3]=(unsigned char)(p[1]+p[5]-1); } }
    return n; }
  return 0; }
static int is_hidraw(int fd){ char p[64],t[64]; snprintf(p,sizeof p,"/proc/self/fd/%d",fd); ssize_t n=readlink(p,t,sizeof t-1); if(n<=0) return 0; t[n]=0; return strncmp(t,"/dev/hidraw",11)==0; }
ssize_t write(int fd,const void*b,size_t n){ static ssize_t(*real)(int,const void*,size_t); if(!real) real=dlsym(RTLD_NEXT,"write");
  if(n<=130 && fd>2 && is_hidraw(fd)){ logf_(); dump("WRITE",fd,0,b,(int)n,0,0); ssize_t r=real(fd,b,n); int e=errno; fprintf(lf,"   -> ret=%zd errno=%d\n",r,e); errno=e; return r; }
  return real(fd,b,n); }
int ioctl(int fd, unsigned long req, ...){
  static int (*real)(int,unsigned long,...);
  if(!real) real=dlsym(RTLD_NEXT,"ioctl");
  va_list ap; va_start(ap,req); void*arg=va_arg(ap,void*); va_end(ap);
  if(((req>>8)&0xff)=='H'){
    unsigned nr=req&0xff; int n=(req>>16)&0x3fff; logf_();
    if(nr==0x06){ dump("SET",fd,req,arg,n,0,0);
      static const struct{unsigned char id;int len;} T[]={{4,56},{5,15},{6,9},{7,5},{8,59},{9,64},{10,8},{11,8},{12,10},{0x10,8},{0xa0,8},{0x22,64}};
      unsigned char pad[130]; const unsigned char*b=arg;
      for(unsigned i=0;i<sizeof T/sizeof*T;i++) if(T[i].id==b[0] && n<T[i].len){ memset(pad,0,sizeof pad); memcpy(pad,b,n); n=T[i].len; req=(req&~(0x3fffUL<<16))|((unsigned long)n<<16); arg=pad; fprintf(lf,"   (padded to %d)\n",n); break; }
      int r=real(fd,req,arg); int e=errno; fprintf(lf,"   -> ret=%d errno=%d\n",r,e); errno=e; return r; }
    if(nr==0x01){ int r=real(fd,req,arg); if(r==0){ int sz=*(int*)arg; struct{unsigned sz; unsigned char v[4096];} dd; dd.sz=sz;
        if(real(fd,(2UL<<30)|(4100UL<<16)|(0x48UL<<8)|0x02,&dd)==0){ int pl=patch_desc(dd.v,sz,g_desc); if(pl){ g_desc_len=pl; g_orig_len=sz; *(int*)arg=pl; fprintf(lf,"DESC patched %d->%d\n",sz,pl);} } } return r; }
    if(nr==0x02 && g_desc_len){ struct{unsigned sz; unsigned char v[4096];}*dd=arg; int r=real(fd,req,arg); if(r==0){ memcpy(dd->v,g_desc,g_desc_len); dd->sz=g_desc_len; fprintf(lf,"DESC served patched\n"); } return r; }
    if(nr!=0x06&&nr!=0x07){ int r=real(fd,req,arg); int e=errno; fprintf(lf,"IOCTL H nr=%#x n=%d ret=%d\n",nr,n,r); errno=e; return r; }
    if(nr==0x07){ unsigned char id0=((unsigned char*)arg)[0]; int r=real(fd,req,arg); int e=errno; fprintf(lf,"GETID=%02x ",id0); dump("GET",fd,req,arg,n,r,e); errno=e; return r; }
  }
  if(((req>>8)&0xff)=='H' ){}
  return real(fd,req,arg);
}
