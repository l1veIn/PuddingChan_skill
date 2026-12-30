"""Read-only evidence after CLI re-quantization: python compare_native.py ART_DIR 4 5"""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image

def compare(art, first, second):
    folder = Path(art).resolve(strict=True) / '定妆'
    results = {}
    for side in ('正面', '背面'):
        sources = []
        for number in (int(first), int(second)):
            path = folder / f'落格_{number}_{side}.png'
            with Image.open(path) as image:
                array = np.asarray(image.convert('RGBA')).astype('int16')
            array[array[:,:,3] == 0] = 0
            sources.append(array)
        a, b = sources
        if a.shape != b.shape:
            raise ValueError('原寸画布发生变化，先人工复核姿势与坐标')
        mask = (a[:,:,3] != 0) | (b[:,:,3] != 0)
        if not mask.any():
            raise ValueError('没有可见像素')
        v = np.abs(a[mask] - b[mask])
        results[side] = dict(foreground_pixels=int(mask.sum()), visible_pixels_changed=int((v > 0).any(axis=-1).sum()),
                             changed_alpha=int((v[:,3]!=0).sum()), rgb_mae=float(v[:,:3].mean()), rgb_max=int(v[:,:3].max()))
    return results

def distant_fragments(alpha):
    """Inspect only, leave even suspicious pixels untouched. Eight neighbours."""
    if alpha.shape != (500,500):
        raise ValueError("仅检查 500 × 500 的本体格")
    ids=set(np.flatnonzero(np.pad(alpha>0,1)).tolist())
    components=[]
    while ids:
        stack=[ids.pop()]
        for i in stack:
            for step in (-503,-502,-501,-1,1,501,502,503):
                if i+step in ids:
                    ids.remove(i+step)
                    stack.append(i+step)
        components.append(stack)
    if len(components)<2:
        return []
    main=max(components,key=len)
    if len(main)<64:
        return [{"reason":"无明显人物轮廓"}]
    if len(components)>512:
        return [{"reason":"碎片过多，需检查透明背景","count":len(components)}]
    y,x=np.divmod(np.array(main,dtype=np.int64),502)
    flags=[]
    for comp in components:
        if len(comp)>12:
            continue
        points=[divmod(i,502) for i in comp]
        dist=min(int(np.min((x-col)**2+(y-row)**2)) for row,col in points)
        if dist>=12**2:
            ry,cx=min(points)
            flags.append(dict(pixels=len(comp),first_xy=[cx-1,ry-1],distance=round(dist**.5,1)))
    return sorted(flags,key=lambda t:t["first_xy"])


def inspect_body(folder):
    base=Path(folder).resolve(strict=True)
    paths=[p for p in sorted(base.glob("*.png")) if len(p.stem)==4 and p.stem.isascii() and p.stem.isdigit()]
    if not paths:
        raise ValueError("缺少四位编号的本体格")
    result={}
    for p in paths:
        if p.is_symlink() or p.resolve().parent!=base:
            raise ValueError("拒绝读取重定向文件")
        with Image.open(p) as im:
            if im.size!=(500,500) or im.mode!="RGBA":
                raise ValueError("非 500 × 500 RGBA 本体格 "+p.name)
            found=distant_fragments(np.asarray(im.getchannel("A")))
            if found:
                result[p.stem]=found
    return {"scanned":len(paths),"review":result,"approved":False}


if __name__ == '__main__':
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv)==3 and sys.argv[1]=="--scan":
        print(json.dumps(inspect_body(sys.argv[2]),ensure_ascii=False,indent=2))
        raise SystemExit(0)
    print(json.dumps(compare(*sys.argv[1:]), ensure_ascii=False, indent=2))
