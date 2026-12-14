import sys, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
E=json.load(open(sys.argv[1])); OUT=sys.argv[2]
NAVY="#1B2A41"; GREY="#5F6B7A"; LIGHT="#B9C4D2"; ACC="#2E5C8A"; BRICK="#9E3B36"
plt.rcParams.update({"font.family":"Arial","font.size":11,"axes.edgecolor":GREY,"axes.labelcolor":NAVY,
  "xtick.color":GREY,"ytick.color":GREY,"axes.spines.top":False,"axes.spines.right":False})
R=sorted(E["plot_data"]["ranges_example"],key=lambda r:r["fitted"])
x=np.arange(len(R))
fig,ax=plt.subplots(figsize=(7.6,4.85),dpi=220)
for i,r in enumerate(R):
    ax.plot([i,i],[r["lo"],r["hi"]],color=LIGHT,lw=5,solid_capstyle="butt",zorder=1)
    ax.plot([i-.3,i+.3],[r["fitted"]]*2,color=NAVY,lw=1.2,zorder=2)
ins=[r for r in R if not r["outside"]]; out=[r for r in R if r["outside"]]
ax.scatter([x[i] for i,r in enumerate(R) if not r["outside"]],[r["listed"] for r in ins],s=16,color=ACC,zorder=3,label="Listed price, inside range")
ax.scatter([x[i] for i,r in enumerate(R) if r["outside"]],[r["listed"] for r in out],s=40,marker="x",color=BRICK,lw=2,zorder=4,label="Listed price, outside: flag for review")
ax.set_yscale("log"); ax.minorticks_off()
t=[500,1000,2000,5000,10000]; ax.set_yticks(t); ax.set_yticklabels(["$500","$1k","$2k","$5k","$10k"])
ax.set_xticks([]); ax.set_xlabel("40 random test stones, sorted by fitted price"); ax.set_ylabel("Price (log scale)")
from matplotlib.lines import Line2D
h,l=ax.get_legend_handles_labels()
h=[Line2D([0],[0],color=LIGHT,lw=5)]+h; l=["90% CQR range (tick = fitted price)"]+l
ax.legend(h,l,frameon=False,loc="upper left",fontsize=10)
fig.tight_layout(); fig.savefig(f"{OUT}/ranges_example.png",facecolor="white"); plt.close()
print(len(out),"outside of",len(R))
