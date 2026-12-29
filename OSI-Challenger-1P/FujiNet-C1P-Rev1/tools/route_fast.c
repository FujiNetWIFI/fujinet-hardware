/* finish_route.py's two slow loops: A* over two layers, and the distance field of a filled polygon. */
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct { float f, g; int s; } node;
static node *heap; static size_t cnt, cap;
static void push(node n){ if(cnt==cap){cap=cap?cap*2:1<<20;heap=realloc(heap,cap*sizeof(node));}
 size_t i=cnt++; while(i){size_t p=(i-1)/2; if(heap[p].f<=n.f)break; heap[i]=heap[p]; i=p;} heap[i]=n;}
static node pop(void){ node r=heap[0], l=heap[--cnt]; size_t i=0; for(;;){size_t c=2*i+1; if(c>=cnt)break;
 if(c+1<cnt&&heap[c+1].f<heap[c].f)c++; if(heap[c].f>=l.f)break; heap[i]=heap[c]; i=c;} heap[i]=l; return r;}
/* arrays: [2][H][W]; start/goal layer masks; returns path length into out (states, goal first) or 0 */
int astar(int H,int W,const unsigned char*fr,const unsigned char*vf,const float*pen,const float*vpen,
 int sy,int sx,int sm,int ty,int tx,int tm,float res,float viac,int*out,int maxout){
 int N=H*W; float*best=malloc(2*N*sizeof(float)); int*prev=malloc(2*N*sizeof(int));
 for(int i=0;i<2*N;i++){best[i]=1e18f;prev[i]=-1;} cnt=0; int found=-1;
 #define HH(y,x) (res*hypotf((y)-ty,(x)-tx))
 for(int L=0;L<2;L++) if(sm>>L&1){int s=L*N+sy*W+sx;best[s]=0;push((node){HH(sy,sx),0,s});}
 while(cnt){ node n=pop(); int s=n.s,L=s/N,c=s%N,y=c/W,x=c%W;
  if(y==ty&&x==tx&&(tm>>L&1)){found=s;break;} if(n.g>best[s])continue;
  const unsigned char*f=fr+L*N; const float*p=pen+L*N;
  for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++){ if(!dy&&!dx)continue; int ny=y+dy,nx=x+dx;
   if(ny<0||nx<0||ny>=H||nx>=W||!f[ny*W+nx])continue; if(dy&&dx&&!(f[y*W+nx]&&f[ny*W+x]))continue;
   float g=n.g+res*(dy&&dx?1.41421356f:1.f)+p[ny*W+nx]; int t=L*N+ny*W+nx;
   if(g<best[t]-1e-5f){best[t]=g;prev[t]=s;push((node){g+HH(ny,nx),g,t});}}
  if(vf[c]){int t=(1-L)*N+c; float g=n.g+viac+vpen[c]; if(g<best[t]-1e-5f){best[t]=g;prev[t]=s;push((node){g+HH(y,x),g,t});}}}
 int k=0; for(int s=found;s>=0&&k<maxout;s=prev[s])out[k++]=s; free(best);free(prev); return k;}
/* distance to polygon (0 inside), exact within far, else inf */
void poly(int n,const double*px,const double*py,int H,int W,const double*xs,const double*ys,double far_,float*out){
 for(int y=0;y<H;y++)for(int x=0;x<W;x++)out[y*W+x]=INFINITY;
 double*cr=malloc(n*sizeof(double));
 for(int i=0;i<n;i++){int j=(i+1)%n;double ax=px[i],ay=py[i],dx=px[j]-ax,dy=py[j]-ay,L=dx*dx+dy*dy;
  double lx=fmin(ax,px[j])-far_,hx=fmax(ax,px[j])+far_,ly=fmin(ay,py[j])-far_,hy=fmax(ay,py[j])+far_;
  for(int y=0;y<H;y++){if(ys[y]<ly||ys[y]>hy)continue;for(int x=0;x<W;x++){if(xs[x]<lx||xs[x]>hx)continue;
   double t=L==0?0:((xs[x]-ax)*dx+(ys[y]-ay)*dy)/L;t=t<0?0:t>1?1:t;double d=hypot(xs[x]-ax-t*dx,ys[y]-ay-t*dy);if(d<out[y*W+x])out[y*W+x]=d;}}}
 for(int y=0;y<H;y++){int k=0;for(int i=0;i<n;i++){int j=(i+1)%n;if((py[i]>ys[y])!=(py[j]>ys[y]))cr[k++]=px[i]+(ys[y]-py[i])*(px[j]-px[i])/(py[j]-py[i]);}
  if(k)for(int x=0;x<W;x++){int c=0;for(int i=0;i<k;i++)c^=xs[x]<cr[i];if(c)out[y*W+x]=0;}}
 free(cr);}
