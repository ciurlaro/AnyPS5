#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <linux/userfaultfd.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#define P 4096ul
#define N 16384ul
static int uffd, pm; static char *m; static atomic_int stop; static unsigned char hit[N]; static unsigned long armFail,moving;
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int arm(uint64_t a,uint64_t b){struct uffdio_writeprotect w={.range={a,b-a},.mode=UFFDIO_WRITEPROTECT_MODE_WP};return ioctl(uffd,UFFDIO_WRITEPROTECT,&w);}
static void again(struct page_region*r,long c,int onlyMoving){
  static struct page_region q[256]; uint64_t at=r[0].start,end=r[c-1].end; long i=0;
  while(at<end){struct pm_scan_arg s={.size=sizeof s,.start=at,.end=end,.vec=(uint64_t)q,.vec_len=256,.category_anyof_mask=PAGE_IS_WRITTEN|PAGE_IS_SWAPPED,.return_mask=PAGE_IS_WRITTEN|PAGE_IS_SWAPPED};
    long n=ioctl(pm,PAGEMAP_SCAN,&s); if(n<0){perror("again");exit(2);}
    for(long k=0;k<n;k++){ if(onlyMoving&&(q[k].categories&PAGE_IS_WRITTEN)) continue; while(i<c&&r[i].end<=q[k].start)i++; for(long j=i;j<c&&r[j].start<q[k].end;j++){uint64_t a=r[j].start>q[k].start?r[j].start:q[k].start,b=r[j].end<q[k].end?r[j].end:q[k].end; if(arm(a,b))armFail++; moving+=(b-a)/P;} }
    if(s.walk_end<=at||s.walk_end>=end)break; at=s.walk_end;}}
static long scan(int how){ /* 0 scan re-arms, 1 list then arm, 2 scan re-arms then arm, 3 scan re-arms, second look finds lost ones */
  static struct page_region r[256]; uint64_t at=(uint64_t)m,end=at+N*P; long pages=0;
  while(at<end){struct pm_scan_arg s={.size=sizeof s,.flags=PM_SCAN_CHECK_WPASYNC|(how!=1?PM_SCAN_WP_MATCHING:0),.start=at,.end=end,.vec=(uint64_t)r,.vec_len=256,.category_mask=PAGE_IS_WRITTEN,.return_mask=PAGE_IS_WRITTEN};
    long c=ioctl(pm,PAGEMAP_SCAN,&s); if(c<0){perror("scan");exit(2);}
    if(how>=3&&c>0) again(r,c,how==4);
    for(long i=0;i<c;i++){ if(how==1||how==2) if(arm(r[i].start,r[i].end)) armFail++;
      for(uint64_t a=r[i].start;a<r[i].end;a+=P){hit[(a-(uint64_t)m)/P]=1;pages++;} }
    if(s.walk_end<=at||s.walk_end>=end)break; at=s.walk_end;}
  return pages;}
static void *writer(void *x){unsigned s=(uintptr_t)x; unsigned long v=1; while(!atomic_load(&stop)){unsigned p=rand_r(&s)%N; atomic_fetch_add((atomic_ulong*)(m+p*P+8*(uintptr_t)x),1); if(++v%64==0) usleep(1);} return 0;}
int main(int argc,char**argv){
  int shared=atoi(argv[1]); double secs=atof(argv[2]);
  uffd=syscall(SYS_userfaultfd,O_CLOEXEC|O_NONBLOCK); struct uffdio_api api={.api=UFFD_API,.features=UFFD_FEATURE_WP_ASYNC|UFFD_FEATURE_WP_UNPOPULATED}; if(ioctl(uffd,UFFDIO_API,&api)){perror("api");return 2;}
  pm=open("/proc/self/pagemap",O_RDONLY); int fd=-1; if(shared){fd=memfd_create("t",0);ftruncate(fd,N*P);}
  m=mmap(0,N*P,PROT_READ|PROT_WRITE,shared?MAP_SHARED:MAP_PRIVATE|MAP_ANONYMOUS,fd,0); madvise(m,N*P,MADV_NOHUGEPAGE);
  struct uffdio_register g={.range={(uint64_t)m,N*P},.mode=UFFDIO_REGISTER_MODE_WP}; if(ioctl(uffd,UFFDIO_REGISTER,&g)){perror("reg");return 2;}
  const char*names[]={"scan re-arms (today)","list, then arm","scan re-arms, then arm","scan re-arms, then arm the lost ones","scan re-arms, then arm those still moving"};
  for(int turn=0;turn<12;turn++){ const int order[3]={0,3,4}; int how=order[turn%3]; long falseW=0,rounds=0,badRounds=0; double t=now();
    while(now()-t<secs){ if(rounds%4==0) madvise(m,N*P,shared?MADV_REMOVE:MADV_DONTNEED); for(unsigned long p=0;p<N;p++) m[p*P]=(char)rounds; long got=scan(how); if(got<(long)N){printf("MISSED %ld\n",N-got);} usleep(3000); long f=scan(how); usleep(1000); f+=scan(how); falseW+=f; badRounds+=f>0; rounds++; }
    printf("FALSE %s, %s: %ld rounds, %ld with false writes, %ld pages; arm failures %lu, re-armed after a second look %lu\n",shared?"shared":"private",names[how],rounds,badRounds,falseW,armFail,moving); moving=0; fflush(stdout);}
  return 0;}
void*spin(void*x){while(!atomic_load(&stop));return x;}
