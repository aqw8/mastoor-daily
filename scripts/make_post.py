"""Build today's Instagram image post (4:5) and its story (9:16).

python scripts/make_post.py OUT_DIR [--date YYYY-MM-DD]

Writes OUT_DIR/post-<date>.jpg, OUT_DIR/story-<date>.jpg and OUT_DIR/post-<date>.json.
Quran text is verbatim Tanzil Uthmani; only whole verses are shown.
"""
import argparse, datetime, json, os

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK, SUB, PAPER = (38, 36, 32), (122, 116, 106), (233, 229, 220)
AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def font(n, s):
    return ImageFont.truetype(os.path.join(ROOT, "fonts", n), s)


def paper(w, h, base=PAPER, sigma=18):
    noise = Image.effect_noise((w, h), sigma).filter(ImageFilter.GaussianBlur(0.6))
    img = Image.new("RGB", (w, h), base)
    dark = Image.new("RGB", (w, h), tuple(c - 22 for c in base))
    return Image.composite(dark, img, noise.point(lambda v: max(0, min(255, (v - 128) * 3))))


def tw(d, s, f):
    return d.textlength(s, font=f, direction="rtl", language="ar")


def center(d, y, s, f, fill, w):
    d.text(((w - tw(d, s, f)) / 2, y), s, font=f, fill=fill, direction="rtl", language="ar")


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tw(d, t, f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + [cur] if cur else lines


def draw_post(text, ref, label):
    W, H = 1080, 1350
    img = paper(W, H)
    d = ImageDraw.Draw(img)
    size = 72
    while True:
        f = font("AmiriQuran.ttf", size)
        lines = wrap(d, text, f, W - 240)
        lh = int(size * 1.9)
        if len(lines) * lh <= 780 or size <= 40:
            break
        size -= 2
    y = H // 2 - len(lines) * lh // 2 - 40
    for i, ln in enumerate(lines):
        center(d, y + i * lh, ln, f, INK, W)
    center(d, y + len(lines) * lh + 55, ref, font("Tajawal-Regular.ttf", 30), SUB, W)
    if label:
        center(d, 150, label, font("Tajawal-Medium.ttf", 30), SUB, W)
    icon = Image.open(os.path.join(ROOT, "brand", "icon.png")).convert("RGBA").resize((46, 46), Image.LANCZOS)
    ft = font("Tajawal-Bold.ttf", 28)
    wv = tw(d, "مسطور", ft)
    x0 = (W - (wv + 58)) / 2
    img.paste(icon, (int(x0 + wv + 12), H - 118), icon)
    d.text((x0, H - 112), "مسطور", font=ft, fill=(90, 86, 78), direction="rtl", language="ar")
    return img


def draw_story(post):
    W, H = 1080, 1920
    img = paper(W, H, (224, 220, 211))
    cw = 920
    chh = int(post.height * cw / post.width)
    card = post.resize((cw, chh), Image.LANCZOS)
    x, y = (W - cw) // 2, (H - chh) // 2 - 40
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle([x, y + 14, x + cw, y + chh + 14], radius=40, fill=95)
    img.paste(Image.new("RGB", (W, H), (150, 145, 136)), (0, 0), sh.filter(ImageFilter.GaussianBlur(26)))
    m = Image.new("L", (cw, chh), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, cw, chh], radius=40, fill=255)
    img.paste(card, (x, y), m)
    d = ImageDraw.Draw(img)
    d.text((x + 16, y + chh + 30), "@mastoor.app", font=font("Tajawal-Bold.ttf", 36), fill=(96, 92, 84))
    return img


def build(out, day):
    assert features.check("raqm"), "Pillow needs libraqm for Arabic shaping"
    cfg = json.load(open(os.path.join(ROOT, "config.json")))
    pc = cfg["posts"]
    quran = json.load(open(os.path.join(ROOT, "data", "uthmani.json")))
    chapters = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "chapters.json")))["chapters"]}
    i = (day - datetime.date.fromisoformat(pc["start_date"])).days
    kind = "dua" if i % 2 == 0 else "ayah"
    lst = pc["duas"] if kind == "dua" else pc["ayat"]
    s, a, b = lst[(i // 2) % len(lst)]
    verses = quran[str(s)][a - 1:b]
    basmala = quran["1"][0]["text"]
    parts = []
    for v in verses:
        t = v["text"]
        if v["verse"] == 1 and s not in (1, 9) and t.startswith(basmala + " "):
            t = t[len(basmala) + 1:]
        parts.append(f"{t} ﴿{str(v['verse']).translate(AR)}﴾")
    text = " ".join(parts)
    span = str(a).translate(AR) + ("" if a == b else "–" + str(b).translate(AR))
    ref = f"[{chapters[s]['name']}: {span}]"
    label = "دعاء من القرآن" if kind == "dua" else ""

    post = draw_post(text, ref, label)
    story = draw_story(post)
    os.makedirs(out, exist_ok=True)
    stem = day.isoformat()
    post.save(os.path.join(out, f"post-{stem}.jpg"), quality=92)
    story.save(os.path.join(out, f"story-{stem}.jpg"), quality=92)
    caption = "\n".join([f"﴿{text}﴾", ref, "",
                         "📖 مسطور: القرآن الكريم — مصحف بلا إعلانات ولا حساب، يعمل دون إنترنت",
                         "حمّله مجاناً من App Store (الرابط في البايو)", "", cfg["post_hashtags"]])
    meta = {"date": stem, "kind": kind, "surah": s, "from": a, "to": b,
            "post_file": f"post-{stem}.jpg", "story_file": f"story-{stem}.jpg", "caption": caption}
    with open(os.path.join(out, f"post-{stem}.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--date")
    args = ap.parse_args()
    riyadh = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()
    build(args.out, datetime.date.fromisoformat(args.date) if args.date else riyadh)
