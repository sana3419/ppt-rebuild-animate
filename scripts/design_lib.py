"""A 段公共：读规划单和风格卡、拼每页提示词（规则见 reference/image_prompts.md、design_rules.md）。
目录约定（项目内）：
  design/plan.json                 规划单（templates/plan.example.json）
  design/styles/<名>.json          风格卡（templates/style.example.json）；plan.deck.style 指定用哪张
  design/pages/pNN/                正式设计稿：prompt.txt、result.png、v1.png…、log
  design/samples/<风格>/pNN/       风格样张
  design/approved.json             已认可的页（永不重出）
  design/redo.json                 {"pNN": "审查意见"}，下次生成时强制重出并附上意见
  design/review/pNN.json           审查 Agent 结果：{"transcript": [...], "scores": {...}, "issues": [...], "verdict": "PASS|FAIL"}"""
import os, re, json
from common import W, P

def load_json(path, default=None):
    try: return json.load(open(path, encoding="utf8"))
    except (FileNotFoundError, json.JSONDecodeError):
        if default is None: raise
        return default

def plan(): return load_json(P("design", "plan.json"))
def style(name=None):
    name = name or plan()["deck"]["style"]
    return load_json(P("design", "styles", f"{name}.json"))
def pages(): return {p["id"]: p for p in plan()["pages"]}
def approved(): return set(load_json(P("design", "approved.json"), []))
def redo(): return load_json(P("design", "redo.json"), {})

def page_dir(pid, sample_style=None):
    return P("design", "samples", sample_style, pid) if sample_style else P("design", "pages", pid)

def style_text(st):
    c = "；".join(f"{k} {v}" for k, v in st["colors"].items())
    f = "；".join(f"{k}：{v}" for k, v in st["fonts"].items())
    return (f"【整套风格，所有页一致】基底：{st['base']}。{st['behavior']}\n"
            f"画面渲染：{st['rendering']}\n跨页母题：{st['motif']}\n"
            f"颜色角色：{c}。比例：背景色铺满大面积，主色撑起主体形状，强调色稀少（不超过画面 5%，只给关键数字和关键词），"
            f"同色系可以有明暗和材质过渡，不要另起一套配色。\n字体：{f}。")

def ref_images(pg, deck, sample_style=None):
    """返回 [(路径, 说明)]：先风格参考，再本页用户照片"""
    refs = [(P(r), "风格参考（已认可的页面）：只学它的视觉语言——底色、质感、卡片、标题字、光效、母题，不照抄它的版式和文字")
            for r in deck.get("style_refs", [])]
    for im in pg.get("images", []):
        refs.append((P(im["file"]), f"本页必须使用的素材「{os.path.basename(im['file'])}」：{im.get('use', '')}"
                     + ("；截图/证书/图表，不裁不改" if im.get("no_crop") else "；可裁切、加渐变遮罩，但不重画、不改人物")))
    return refs

# 写实摄影约束：AI 味主要来自发光金线、塑料质感、虚构车型和整片滤镜，按真实相机和真实光源去写
REALISM = """【写实要求：画面里的场景要像纪实摄影照片，不是电影海报、CG 渲染或概念图】
- 拍摄方式：全画幅相机，35mm 定焦，f/8，ISO 1600；夜景用日落后约 20 分钟的蓝调时刻，天空是自然的深蓝到灰蓝渐变，地平线只剩一点暗橙余晖。
- 只用真实光源（路灯、站区灯、车灯、窗内灯光）；自然白平衡，饱和度中等偏低，暗部有正常相机噪点和轻微暗角，不过度锐化。
- 钢轨只在顶面有一道窄而断续的冷色反光，不发光；轨枕是混凝土，道砟是灰色碎石，有灰尘锈迹；接触网立柱、腕臂、吊弦符合中国高铁实际，导线细而自然下垂。
- 列车画成中国复兴号 CR400 系列动车组的真实外形和涂装（银白车身、侧面细色带），不虚构车型。
- 禁止：发光的金色线条或光带、镜头光晕、星芒、光粒子、HDR 质感、塑料般光滑的表面、过度对称构图、整片单色滤镜。"""

# 比赛级作品的共同做法（design_rules §3c 的要点），每页都附
PRO = """【比赛级版面要求】
- 背景延续封面：用封面同一场景的图铺底，压主色罩，不做白底页；页眉全套一致：左上标题，右侧一句结论式副标题。
- 上标题、中证据、下结论：页底一条通栏结论条（如果本页文字里有结论句就放在这里，不新增文字）。
- 模块用切角或双线框、标签骑在卡片上沿、编号做成超大低对比的底层字；人物和设备抠图出血，不装方框。
- 关键数字放大到正文 3–4 倍、单位缩小；对比时把我方一列浮起高亮；图表去网格、按主题配色，不用 3D 饼图。"""

HARD = """【硬规则】
- 色值和颜色名只是渲染指引，不得以文字形式出现在画面上。
- 页面上的中文必须逐字使用上面「本页文字」给出的内容，不增、不删、不改写、不补充说明文字；每一条都必须出现，长句可以按语义换行。
- 除给出的文字外，不要任何额外文字、字母、数字、水印、标识、品牌 logo；不新画可辨认的真人脸、警徽和真实单位徽标（附图用户照片里原有的保持原样，不涂掉）。
- 数据照给出的数值画，不编造刻度和数据。
- 这是一页 16:9 的 PPT（1920×1080），不是海报：页边留安全距离，文字清晰可读，大屏后排也能看清。
- 完成后把图片保存为当前目录下的 result.png，只回复 OK。不要走需要 API key 的命令行备用方案。"""

def page_text(pg, deck):
    lines = []
    if pg.get("header"): lines.append(f"页眉小字：{pg['header']}")
    if pg.get("page_no"): lines.append(f"页码小字：{pg['page_no']}")
    if deck.get("footer") and pg.get("rhythm") != "anchor": lines.append(f"页脚小字：{' '.join(deck['footer'])}")
    lines.append(f"标题：{pg['title']}")
    for t in pg.get("content", []):  # 原稿里的软换行（\v 或 \n）保留为换行
        lines.append("- " + "\n  ".join(re.split(r"[\v\n]", t)))
    return "\n".join(lines)

def build_prompt(pg, st, deck, refs, note=None):
    rhythm = {"anchor": "结构页（封面/章节/目录/结尾），开阔、主视觉强",
              "dense": "信息页，紧凑但不拥挤，用色面分区", "breathing": "呼吸页，大留白，一句话或一个数字"}
    parts = [style_text(st)]
    if refs:
        parts.append("【附图】" + "；".join(f"附图{i}：{d}" for i, (_, d) in enumerate(refs, 1)) + "。")
    parts.append(
        f"【本页】{rhythm.get(pg.get('rhythm'), '')}。\n"
        f"版式骨架：{pg['skeleton']}。\n"
        f"视觉重量载体（必须有，撑起整页）：{pg['weight']}。\n"
        f"唯一焦点（全页最醒目，用强调色）：{pg['focus']}。\n"
        + (f"补充：{pg['layout_notes']}。\n" if pg.get("layout_notes") else "")
        + "不要做成「白底 + 浅色卡片 + 细线」的平淡页面；卡片是容器，不是构图。\n"
        f"【本页文字】（每行一条；行首的「- 」不是文字，不要画出来）\n{page_text(pg, deck)}")
    parts.append(PRO)
    if st.get("realism"): parts.append(REALISM)
    if st.get("bans"): parts.append("【画面禁止】" + "；".join(st["bans"]) + "。")
    if deck.get("bans"): parts.append("【不得出现的说法】" + "、".join(f"「{b}」" for b in deck["bans"]) + "。")
    parts.append(HARD)
    if note: parts.append(f"【上一版被退回，只针对这些问题修改，其余保持】{note}")
    return "\n\n".join(parts)
