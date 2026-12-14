import sys, json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
CSV = sys.argv[1]; OUT = sys.argv[2]
INK="#1B2A41"; GREY="#5F6B7A"; LIGHT="#D9DEE5"; ACC="#2E5C8A"
plt.rcParams.update({"font.family":"Arial","font.size":11,"axes.edgecolor":GREY,"axes.labelcolor":INK,
  "xtick.color":GREY,"ytick.color":GREY,"axes.spines.top":False,"axes.spines.right":False})
raw=pd.read_csv(CSV); raw=raw.drop(columns=[c for c in raw.columns if c.startswith("Unnamed")])
bad=(raw[["x","y","z"]]<=0).any(axis=1)|(raw[["x","y","z"]]>30).any(axis=1); d=raw[~bad]
assert len(d)==53917
# scatter
fig,ax=plt.subplots(figsize=(6.4,4.2),dpi=220)
ax.scatter(d.carat,d.price,s=2,c="#B9C4D2",alpha=.25,linewidths=0,rasterized=True)
bins=np.arange(.2,2.6,.1)
for g,c,lw in (("I1",INK,1.6),("IF",ACC,2.4)):
    s=d[d.clarity==g].copy(); s["b"]=pd.cut(s.carat,bins); m=s.groupby("b",observed=True).price.median()
    x=[(b.left+b.right)/2 for b in m.index]; ax.plot(x,m.values,color=c,lw=lw)
    ax.text(x[-1]*1.04,m.values[-1],g,color=c,fontsize=12,fontweight="bold",va="center")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks([.25,.5,1,2,4]); ax.set_xticklabels(["0.25","0.5","1","2","4"])
ax.set_yticks([500,1000,2000,5000,10000]); ax.set_yticklabels(["$500","$1k","$2k","$5k","$10k"])
ax.minorticks_off(); ax.set_xlabel("Carat (log scale)"); ax.set_ylabel("Listed price (log scale)")
fig.tight_layout(); fig.savefig(f"{OUT}/price_carat.png",transparent=False,facecolor="white"); plt.close()
# 1-carat histogram
one=d[d.carat==1.0].price
edges=np.arange(2000,13001,500); h,_=np.histogram(one,edges)
json.dump({"one_ct":{"labels":[f"{int(e/1000) if e%1000==0 else e/1000}k" for e in edges[:-1]],"counts":h.tolist(),
  "p05":float(one.quantile(.05)),"p95":float(one.quantile(.95)),"n":int(len(one))}},open(f"{OUT}/data.json","w"))
print(len(one), one.quantile(.05), one.quantile(.95), h.sum())
