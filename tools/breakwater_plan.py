"""Optional static plan & Sculta source. No dependency from the headless runner."""
from pathlib import Path
import argparse
from tools.breakwater import Map


def sculta(world):
    lines=[]
    for i,(lo,hi) in enumerate(world.spatial.boxes):
        def vec(seq):
            return ",".join(f"{n*world.data['meters_per_unit']:.8f}" for n in seq)
        sizes=vec(h-l for l,h in zip(lo,hi))
        point=vec((l+h)/2 for l,h in zip(lo,hi))
        lines.append(f"hull{i:03d} = box({sizes}) | move({point})")
    return "\n".join(lines)+"\n"


def plan(world):
    data=world.data
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 910" width="1080" height="910">',
           '<rect width="1080" height="910" fill="#f7f6f1"/>',
           '<g font-family="Microsoft YaHei, sans-serif" fill="#163544">']
    def label(x,y,s,size=14,color="#163544"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{s}</text>')
    label(35,40,"PROJECT PILOT   /   BREAKWATER     01",15)
    label(35,78,"防波堤    训练结构平面图",28)
    label(695,74,"北 ↑     ·     Z 轴向上")
    def xy(x,y):
        return 270+x*.19,607-y*.19
    parts.append('<rect x="23" y="96" width="759" height="759" fill="#e6e7e3"/>')
    for name,b in data["buildings"].items():
        x,y=xy(*b["center"])
        w,h=b["width"]*.19,b["depth"]*.19
        fill="#bad3da" if b["core"] else "#d6d9d6"
        parts.append(f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" stroke="#506b75"/>')
        label(x-13,y-6,name[1:3],12)
        label(x-13,y+15,str(b["roof"]),11,"#486879")
    def path(seq,color,width):
        points=" ".join("%.1f,%.1f"%xy(x,y) for x,y,_ in seq)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')
    for points in data["streets"].values():
        path(points,"#159875",5)
    for points in [data["routes"]["spiral"]]:
        path(points,"#c65028",3)
        for i,(x,y,_) in enumerate(points):
            a,b=xy(x,y)
            parts.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="#c65028"/>')
            label(a+9,b+1,str(i) if i else "S",11,"#913316")
    path([(-1300,-1140,0),(2680,-675,0)],"#74808f",13)
    label(806,125,"结构数据",20)
    label(806,162,f'{len(data["buildings"])} 栋主体建筑')
    label(806,192,f'{len(world.spatial.boxes)} 个轴对齐碰撞盒')
    label(806,222,"4 条屋顶路线 · 6 条街廊")
    label(806,252,"双向共 20 个场景")
    label(806,320,"图例",20)
    for i,(color,caption) in enumerate((("#9fc4d2","核心屋顶"),("#c6cbc9","外围建筑"),
                    ("#c65028","内旋路线示例"),("#159875","地面通道"),("#74808f","高架货运线"))):
        y=350+35*i
        parts.append(f'<rect x="807" y="{y}" width="23" height="10" fill="{color}"/>')
        label(841,y+10,caption)
    label(806,555,"楼内上行数字为编号，")
    label(806,579,"下行为屋顶标高。")
    label(806,633,"仅示意主要结构。")
    label(806,657,"连桥、设备与精确边界")
    label(806,681,"以 JSON 碰撞盒为准。")
    label(806,810,"合成场地 · 实机尚未验收",14,"#913316")
    label(26,885,"地面 Z = 0     /     屋顶试验坠落线 Z = 141     /     训练运行不加载此图",14)
    return "\n".join(parts+["</g></svg>"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    world=Map()
    args.folder.mkdir(parents=True,exist_ok=True)
    for suffix,text in (("svg",plan(world)),("sculta",sculta(world))):
        with (args.folder/("Breakwater."+suffix)).open("x",encoding="utf-8") as out:
            out.write(text)
