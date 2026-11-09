"""字体检查：本机装了哪些字体，项目布局 / 风格卡用到的字体有没有缺，哪些不能嵌入 PPT。
扫描 $FONT_DIR（系统字体）和 Windows 当前用户字体目录（/mnt/c/Users/*/AppData/Local/Microsoft/Windows/Fonts）。
字体名同时认中文名和英文名（读字体文件 name 表，不依赖第三方库）。
用法：run.sh fonts [关键词]     不带关键词：检查项目用到的字体；带关键词：列出名字含关键词的已装字体"""
import sys, os, re, glob, struct, json, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import W, CFG

def names(path):
    """返回 [(家族名集合, 是否 OTF/CFF, 是否允许嵌入)]，TTC 每个子字体一项"""
    data = open(path, "rb").read()
    offs = [struct.unpack(">I", data[12 + 4 * i:16 + 4 * i])[0] for i in range(struct.unpack(">I", data[8:12])[0])] if data[:4] == b"ttcf" else [0]
    out = []
    for off in offs:
        n = struct.unpack(">H", data[off + 4:off + 6])[0]; tabs = {}
        for i in range(n):
            tag, _, o, l = struct.unpack(">4sIII", data[off + 12 + 16 * i:off + 28 + 16 * i]); tabs[tag] = (o, l)
        fams = set()
        if b"name" in tabs:
            o, _ = tabs[b"name"]; cnt, so = struct.unpack(">HH", data[o + 2:o + 6])
            for i in range(cnt):
                pid, eid, lid, nid, ln, no = struct.unpack(">6H", data[o + 6 + 12 * i:o + 18 + 12 * i])
                if nid not in (1, 4, 16): continue
                raw = data[o + so + no:o + so + no + ln]
                try: fams.add(raw.decode("utf-16-be") if pid in (0, 3) else raw.decode("latin-1"))
                except UnicodeDecodeError: pass
        embed = True
        if b"OS/2" in tabs:
            fs = struct.unpack(">H", data[tabs[b"OS/2"][0] + 8:tabs[b"OS/2"][0] + 10])[0]
            embed = not (fs & 0x0002)                     # fsType 第 1 位 = 禁止嵌入
        out.append((fams, b"CFF " in tabs or b"CFF2" in tabs, embed))
    return out

def installed():
    dirs = [os.environ.get("FONT_DIR", "/mnt/c/Windows/Fonts")] + glob.glob("/mnt/c/Users/*/AppData/Local/Microsoft/Windows/Fonts")
    db = {}
    for d in dirs:
        for f in glob.glob(os.path.join(d, "*")):
            if not f.lower().endswith((".ttf", ".otf", ".ttc")): continue
            try:
                for fams, cff, emb in names(f):
                    for fam in fams: db.setdefault(fam.lower(), (fam, f, cff, emb))
            except Exception: pass
    return db

def used_fonts():
    """项目布局里 text 项的字体 + 风格卡写的字体"""
    used = {}
    for f in sorted(glob.glob(os.path.join(W, "layout", "*.py"))):
        spec = importlib.util.spec_from_file_location("L", f); m = importlib.util.module_from_spec(spec)
        try: spec.loader.exec_module(m)
        except Exception: continue
        for it in getattr(m, "ITEMS", []):
            if it and it[0] == "text" and len(it) > 6 and it[6]: used.setdefault(it[6], set()).add(os.path.basename(f)[:-3])
    for sf in glob.glob(os.path.join(W, "design", "styles", "*.json")):
        for v in json.load(open(sf, encoding="utf8")).get("fonts", {}).values():
            for name in re.split(r"[，,（(]", v)[:1]:
                name = re.sub(r"\s*(加粗|粗体|常规|Bold|Regular)\s*$", "", name.strip())
                if name: used.setdefault(name, set()).add("风格卡")
    return used

def main():
    db = installed()
    if len(sys.argv) > 1:
        kw = sys.argv[1].lower()
        for k, (fam, f, cff, emb) in sorted(db.items()):
            if kw in k: print(f"{fam}  ←  {os.path.basename(f)}{'  [OTF：PowerPoint 不能嵌入]' if cff else ''}{'  [禁止嵌入]' if not emb else ''}")
        return
    print(f"已装字体名 {len(db)} 个；检查项目用到的字体：")
    bad = 0
    for name, where in sorted(used_fonts().items()):
        hit = db.get(name.lower())
        if not hit: bad += 1; print(f"  ✗ 缺  {name}（{'、'.join(sorted(where))}）"); continue
        fam, f, cff, emb = hit
        note = "OTF，PowerPoint 嵌入不了，换电脑会被替换" if cff else ("字体禁止嵌入" if not emb else "可嵌入")
        print(f"  ✓ {name}  ←  {os.path.basename(f)}（{note}）")
    if bad: print("缺的字体装好后重开 PowerPoint 再渲染；推荐字体见 reference/fonts.md")

if __name__ == "__main__":
    main()
