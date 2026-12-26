// Step 2 of the "Probably not busy" estimates (see README.md): a rough model of who drives where.
// Every settlement sends trips to the settlements around it, more to big and near ones, along the
// fastest way. The trips are added up per road piece, for three ideas of how far people drive.
// It also finds dead ends: for a road that is the only way to somewhere, the people living behind it.
// Build: g++ -O3 -march=native -fopenmp trips.cpp -o trips     Run in the work folder: g.bin -> flow.bin
#include <bits/stdc++.h>
using namespace std; typedef double D;
int main(){FILE*f=fopen("g.bin","rb");int64_t h[3];fread(h,8,3,f);int n=h[0],m=h[1],z=h[2];
 vector<int>uv(2*m),ow(m),zn(z);vector<D>t(m),L(m),p(z);
 fread(uv.data(),4,2*m,f);fread(t.data(),8,m,f);fread(ow.data(),4,m,f);fread(L.data(),8,m,f);fread(zn.data(),4,z,f);fread(p.data(),8,z,f);
 vector<vector<array<int,2>>>g(n),u(n);
 for(int e=0;e<m;e++){int a=uv[2*e],b=uv[2*e+1];if(ow[e]>=0)g[a].push_back({b,e});if(ow[e]<=0)g[b].push_back({a,e});u[a].push_back({b,e});u[b].push_back({a,e});}
 vector<vector<int>>zat(n);for(int i=0;i<z;i++)zat[zn[i]].push_back(i);
 const int K=3;D beta[K]={5,12,12};D ex[K]={1,1,1.25};D TM=60;
 vector<D>F(m*(size_t)K,0);
 #pragma omp parallel
 {vector<D>d(n,1e18),q(n*(size_t)K,0),l(m*(size_t)K,0);vector<int>pe(n,-1),pv(n,-1),ord;
  #pragma omp for schedule(dynamic,16)
  for(int s=0;s<z;s++){ord.clear();priority_queue<pair<D,int>,vector<pair<D,int>>,greater<>>Q;vector<int>touched;
   int s0=zn[s];d[s0]=0;touched.push_back(s0);Q.push({0,s0});
   while(!Q.empty()){auto[x,v]=Q.top();Q.pop();if(x>d[v])continue;if(x>TM)break;ord.push_back(v);
    for(auto&a:g[v]){D y=x+t[a[1]];if(y<d[a[0]]){if(d[a[0]]>1e17)touched.push_back(a[0]);d[a[0]]=y;pe[a[0]]=a[1];pv[a[0]]=v;Q.push({y,a[0]});}}}
   D S[K]={0,0,0};
   for(int v:ord)for(int j:zat[v]){for(int k=0;k<K;k++){D w=pow(p[j],ex[k])*exp(-(d[v]+3)/beta[k]);S[k]+=w;if(v!=s0)q[v*(size_t)K+k]+=w;}}
   // half of own demand always leaves the zone when alternatives exist
   for(int i=ord.size()-1;i>0;i--){int v=ord[i];for(int k=0;k<K;k++){D w=q[v*(size_t)K+k];if(w>0){l[pe[v]*(size_t)K+k]+=2*p[s]*w/S[k];q[pv[v]*(size_t)K+k]+=w;}q[v*(size_t)K+k]=0;}}
   for(int k=0;k<K;k++)q[s0*(size_t)K+k]=0;
   for(int v:touched){d[v]=1e18;pe[v]=pv[v]=-1;}
  }
  #pragma omp critical
  for(size_t i=0;i<F.size();i++)F[i]+=l[i];
 }
 // bridges: population behind
 vector<D>np(n,0);for(int i=0;i<z;i++)np[zn[i]]+=p[i];
 vector<int>tin(n,0),low(n,0),par(n,-1),it(n,0);vector<D>sub(np),B(m,1e9);int T=0;
 for(int r=0;r<n;r++)if(!tin[r]){vector<int>st{r},comp;vector<pair<int,int>>br;tin[r]=low[r]=++T;
  while(!st.empty()){int v=st.back();if(it[v]<(int)u[v].size()){auto a=u[v][it[v]++];if(a[1]==par[v])continue;int w=a[0];if(tin[w])low[v]=min(low[v],tin[w]);else{tin[w]=low[w]=++T;par[w]=a[1];st.push_back(w);}}
   else{st.pop_back();if(!st.empty()){int o=st.back();low[o]=min(low[o],low[v]);sub[o]+=sub[v];if(low[v]>tin[o])br.push_back({par[v],v});}}}
  for(auto&b:br)B[b.first]=min(sub[b.second],sub[r]-sub[b.second]);}
 f=fopen("flow.bin","wb");fwrite(F.data(),8,F.size(),f);fwrite(B.data(),8,m,f);}
