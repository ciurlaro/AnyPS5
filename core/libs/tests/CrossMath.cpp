#include <quadmath.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <bit>
#include <limits>
#include <chrono>
#include <string>
#include <cerrno>
#include <type_traits>
#define V __attribute__((sysv_abi))
typedef __float128 Q; typedef long double L;
#define D1(n) extern "C" double V n##_nid_postfix(double); extern "C" float V n##f_nid_postfix(float); extern "C" L V n##l_nid_postfix(L);
#define D2(n) extern "C" double V n##_nid_postfix(double,double); extern "C" float V n##f_nid_postfix(float,float); extern "C" L V n##l_nid_postfix(L,L);
#define ONE(X) X(sin)X(cos)X(tan)X(asin)X(acos)X(atan)X(sinh)X(cosh)X(tanh)X(asinh)X(acosh)X(atanh)X(exp)X(exp2)X(expm1)X(log)X(log2)X(log10)X(log1p)X(cbrt)X(erf)X(erfc)X(tgamma)X(lgamma)X(sqrt)
#define TWO(X) X(pow)X(atan2)X(hypot)X(fmod)X(remainder)
ONE(D1) TWO(D2)
extern "C" double V j0_nid_postfix(double),j1_nid_postfix(double),y0_nid_postfix(double),y1_nid_postfix(double);
extern "C" float V j0f_nid_postfix(float),j1f_nid_postfix(float),y0f_nid_postfix(float),y1f_nid_postfix(float);
static uint64_t s=88172645463325252ull; static uint64_t R(){s^=s<<13;s^=s>>7;s^=s<<17;return s*2685821657736338717ull;}
static double U(){return (R()>>11)*0x1p-53;}
template<class T> T raw(){ if constexpr(std::is_same_v<T,float>) return std::bit_cast<float>((uint32_t)(R()>>32)); else if constexpr(std::is_same_v<T,double>) return std::bit_cast<double>(R()); else { L m=std::ldexp((L)(R()|1ull<<63),-63); int e=(int)(R()>>32)%32766-16382; m=std::ldexp(m,e); return R()>>63?-m:m; } }
template<class T> T gen(){ T sg=(R()>>62)&1?-1:1; switch((R()>>40)%8){
 case 0: return raw<T>();
 case 1: return sg*(T)U()*2;
 case 2: return sg*(T)U()*20;
 case 3: return sg*(T)U()*200;
 case 4: return sg*(T)std::exp2(U()*24-12);
 case 5: { T b=(T)((double)((R()>>40)%400)/2)*sg; return b+(T)(b?std::fabs(b):1)*std::numeric_limits<T>::epsilon()*(T)((int)((R()>>40)%33)-16); }
 case 6: return sg*(T)U()*2000;
 default: { T b=(T)(3.14159265358979323846264338327950288L/2*((R()>>40)%600)); return sg*b*(1+(T)((U()-0.5)*0x1p-12)); } } }
static double budget=1.2;
template<class T> struct Stat{ double mx=0; T a=0,b=0,g=0; Q r=0; long n=0,g1=0,g2=0,cls=0,zs=0; T ca=0,cb=0,cg=0; Q cr=0;
 void add(T x,T y,T got,Q ref){ ++n; const T want=(T)ref; const bool wn=isnanq(ref),gn=std::isnan(got);
  if(wn||gn){ if(wn!=gn){ if(!cls++){ca=x;cb=y;cg=got;cr=ref;} } return; }
  if(std::isinf(want)||std::isinf(got)){ if(want!=got){ T lim=std::numeric_limits<T>::max(); if(!(std::isinf(want)&&std::fabs(got)==lim)&&!(std::isinf(got)&&std::fabs(want)>=lim*(1-4*std::numeric_limits<T>::epsilon()))) if(!cls++){ca=x;cb=y;cg=got;cr=ref;} } return; }
  if(want==0&&got==0){ if(std::signbit(want)!=std::signbit(got)&&ref==0) ++zs; return; }
  int e; frexpq(ref,&e); int p=std::numeric_limits<T>::digits; int ue=e-p; int me=std::numeric_limits<T>::min_exponent-p; if(ue<me)ue=me; Q u=scalbnq(fabsq((Q)got-ref),-ue); double d=(double)u; if(d>1)++g1; if(d>2)++g2; if(d>mx){mx=d;a=x;b=y;g=got;r=ref;} }
 void out(const char*n1,const char*t,bool two){ char q[64],c[64]; quadmath_snprintf(q,64,"%.22Qg",r); quadmath_snprintf(c,64,"%.22Qg",cr); printf("%-10s %-6s n=%-9ld max=%-12.4g >1:%-7ld >2:%-7ld zero:%-5ld class:%-5ld",n1,t,n,mx,g1,g2,zs,cls); if(mx>1) { printf(" | x=%.21Lg",(L)a); if(two)printf(" y=%.21Lg",(L)b); printf(" got=%.21Lg want=%s",(L)g,q);} if(cls){printf(" | CLASS x=%.21Lg",(L)ca); if(two)printf(" y=%.21Lg",(L)cb); printf(" got=%.21Lg want=%s",(L)cg,c);} puts(""); fflush(stdout);} };
static double now(){return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();}
template<class T> void run1(const char*n,const char*t,T(V*f)(T),Q(*r)(Q)){ Stat<T> st; double e=now()+budget; const bool trig=!strncmp(n,"sin",3)||!strncmp(n,"cos",3)||!strncmp(n,"tan",3);(void)trig; do for(int i=0;i<512;i++){T x=gen<T>(); st.add(x,0,f(x),r((Q)x));} while(now()<e); st.out(n,t,false);}
template<class T> void run2(const char*n,const char*t,T(V*f)(T,T),Q(*r)(Q,Q)){ Stat<T> st; double e=now()+budget; const bool mod=!strcmp(n,"fmod")||!strcmp(n,"remainder"); do for(int i=0;i<512;i++){T x=gen<T>(),y=gen<T>(); if(!strcmp(n,"pow")&&(R()>>63)) x=std::fabs(x); if(mod&&std::isfinite(x)&&std::isfinite(y)&&y!=0&&std::fabs(std::ilogb(x)-std::ilogb(y))>2000) continue; st.add(x,y,f(x,y),r((Q)x,(Q)y));} while(now()<e); st.out(n,t,true);}
static Q exp2Q(Q x){ return exp2q(x);} 
int main(int c,char**v){ if(c>2)budget=atof(v[2]); std::string w=v[1];
#define X1(n) if(w==#n){ run1<float>(#n,"float",n##f_nid_postfix,n##q); run1<double>(#n,"double",n##_nid_postfix,n##q); run1<L>(#n,"long",n##l_nid_postfix,n##q); }
#define X2(n) if(w==#n){ run2<float>(#n,"float",n##f_nid_postfix,n##q); run2<double>(#n,"double",n##_nid_postfix,n##q); run2<L>(#n,"long",n##l_nid_postfix,n##q); }
ONE(X1) TWO(X2)
#define B(n) if(w==#n){ run1<float>(#n,"float",n##f_nid_postfix,n##q); run1<double>(#n,"double",n##_nid_postfix,n##q); }
B(j0)B(j1)B(y0)B(y1)
}
