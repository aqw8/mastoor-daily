"""Build today's Mastoor clip: verbatim Tanzil Uthmani text + EveryAyah recitation.

python scripts/make_video.py OUT_DIR [--date YYYY-MM-DD] [--offline-test]

Writes OUT_DIR/<date>.mp4 and OUT_DIR/<date>.json (caption and metadata).
--offline-test skips the network: silent audio timed from word counts, sample tafsir.
"""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile, time, urllib.request

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
XF = 8  # crossfade frames between ayahs
ENC = ["-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS)]

CREAM = (246, 241, 228)
SOFT = (176, 214, 182)
MUTED = (150, 172, 155)
DEEP = (6, 16, 11)
AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def font(name, size):
    return ImageFont.truetype(os.path.join(ROOT, "fonts", name), size)


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def fetch(url, dest=None, tries=4):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mastoor-daily/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read()
            if dest:
                with open(dest, "wb") as f:
                    f.write(data)
            return data
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (k + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


# ---------------------------------------------------------------- drawing
_BG = None


def background():
    global _BG
    if _BG is None:
        g = Image.radial_gradient("L").resize((2600, 2600), Image.BICUBIC)
        g = g.crop((760, 500, 760 + W, 500 + H))  # glow centred a little above middle
        glow = Image.new("RGB", (W, H), (36, 84, 50))
        base = Image.new("RGB", (W, H), DEEP)
        img = Image.composite(base, glow, g.point(lambda v: min(255, int(v * 1.7))))
        # soft wave light near the bottom, echoing the app's promo art
        waves = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(waves)
        for k, (alpha, off) in enumerate([(70, 0), (40, 70)]):
            pts = [(x, H - 330 - off + int(160 * ((x / W) ** 2)) - int(260 * (x / W))) for x in range(0, W + 1, 12)]
            d.line(pts, fill=alpha, width=5 - k * 2)
        waves = waves.filter(ImageFilter.GaussianBlur(3))
        img = Image.composite(Image.new("RGB", (W, H), (120, 200, 135)), img, waves)
        _BG = img
    return _BG.copy()


def tw(d, s, f):
    return d.textlength(s, font=f, direction="rtl", language="ar")


def center(d, y, s, f, fill):
    d.text(((W - tw(d, s, f)) / 2, y), s, font=f, fill=fill, direction="rtl", language="ar")


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if tw(d, t, f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, name, start, minimum, max_w, max_h, lead):
    size = start
    while True:
        f = font(name, size)
        lines = wrap(d, text, f, max_w)
        lh = int(size * lead)
        if len(lines) * lh <= max_h or size <= minimum:
            return f, lines, lh
        size -= 2


def paste_icon(img, size, cx, top):
    icon = Image.open(os.path.join(ROOT, "brand", "icon.png")).convert("RGBA").resize((size, size), Image.LANCZOS)
    halo = Image.new("L", (W, H), 0)
    ImageDraw.Draw(halo).rounded_rectangle([cx - size // 2 - 6, top - 6, cx + size // 2 + 6, top + size + 6],
                                           radius=size // 4, fill=120)
    halo = halo.filter(ImageFilter.GaussianBlur(22))
    img.paste(Image.new("RGB", (W, H), (120, 200, 135)), (0, 0), halo)
    img.paste(icon, (cx - size // 2, top), icon)


def frame(surah_name, text, reciter, mode, tafsir=None, feature=None, basmala_only=False):
    img = background()
    paste_icon(img, 118, W // 2, 120)
    d = ImageDraw.Draw(img)
    center(d, 268, "سُورَةُ " + surah_name, font("AmiriQuran.ttf", 54), SOFT)

    if basmala_only:
        f = font("AmiriQuran.ttf", 96)
        center(d, 860, text, f, CREAM)
    else:
        top, bottom = 430, (1150 if mode == "tafsir" else 1470)
        f, lines, lh = fit(d, text, "AmiriQuran.ttf", 92, 50, W - 200, bottom - top, 1.9)
        y = (top + bottom) // 2 - len(lines) * lh // 2
        for i, ln in enumerate(lines):
            center(d, y + i * lh, ln, f, CREAM)
        if mode == "tafsir" and tafsir:
            box = [90, 1190, W - 90, 1560]
            panel = Image.new("L", (W, H), 0)
            ImageDraw.Draw(panel).rounded_rectangle(box, radius=34, fill=70)
            img.paste(Image.new("RGB", (W, H), (20, 44, 28)), (0, 0), panel)
            d = ImageDraw.Draw(img)
            center(d, box[1] + 26, "التفسير الميسر", font("Tajawal-Bold.ttf", 30), SOFT)
            tf, tl, tlh = fit(d, tafsir, "Tajawal-Regular.ttf", 36, 24, box[2] - box[0] - 70, box[3] - box[1] - 110, 1.5)
            for i, ln in enumerate(tl):
                center(d, box[1] + 84 + i * tlh, ln, tf, CREAM)

    if feature:
        f = font("Tajawal-Medium.ttf", 32)
        w = tw(d, feature, f) + 70
        pill = [(W - w) / 2, H - 395, (W + w) / 2, H - 327]
        d.rounded_rectangle(pill, radius=34, fill=(28, 64, 38), outline=SOFT, width=2)
        center(d, H - 386, feature, f, CREAM)

    center(d, H - 268, "بصوت القارئ " + reciter, font("Tajawal-Medium.ttf", 36), MUTED)
    center(d, H - 205, "مسطور · القرآن الكريم على App Store", font("Tajawal-Bold.ttf", 32), SOFT)
    return img


# ---------------------------------------------------------------- pipeline
def pick(cfg, day):
    i = (day - datetime.date.fromisoformat(cfg["start_date"])).days
    s, a, b = cfg["passages"][i % len(cfg["passages"])]
    rec = cfg["reciters"][i % len(cfg["reciters"])]
    mode = ["tilawa", "tafsir", "feature"][i % 3]
    feat = cfg["features"][(i // 3) % len(cfg["features"])]
    return i, (s, a, b), rec, mode, feat


def build(out_dir, day, offline):
    assert features.check("raqm"), "Pillow needs libraqm for Arabic shaping"
    cfg = json.load(open(os.path.join(ROOT, "config.json")))
    quran = json.load(open(os.path.join(ROOT, "data", "uthmani.json")))
    chapters = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "chapters.json")))["chapters"]}
    basmala = quran["1"][0]["text"]

    i, (s, a, b), rec, mode, feat = pick(cfg, day)
    name = chapters[s]["name"]
    work = tempfile.mkdtemp(prefix="mastoor-")

    # segments: (label, text, ayah_number_or_None, audio_key)
    segs = []
    for v in quran[str(s)][a - 1:b]:
        t = v["text"]
        if v["verse"] == 1 and s not in (1, 9) and t.startswith(basmala + " "):
            segs.append(("basmala", basmala, None, (1, 1)))
            t = t[len(basmala) + 1:]
        segs.append(("ayah", t, v["verse"], (s, v["verse"])))

    # audio, falling back to the next reciters if one is missing on the server
    reciters = cfg["reciters"]
    start = reciters.index(rec)
    for k in range(len(reciters)):
        rec = reciters[(start + k) % len(reciters)]
        try:
            files = []
            for j, (_, txt, _, (ss, aa)) in enumerate(segs):
                p = os.path.join(work, f"a{j:02d}.mp3")
                if offline:
                    secs = max(2.5, 0.62 * len(txt.split()))
                    run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{secs:.2f}", p])
                else:
                    fetch(f"https://everyayah.com/data/{rec['id']}/{ss:03d}{aa:03d}.mp3", p)
                files.append(p)
            break
        except RuntimeError as e:
            print("reciter failed, trying next:", e, file=sys.stderr)
    else:
        raise SystemExit("no reciter available")

    tafsir = {}
    if mode == "tafsir":
        try:
            for _, _, n, _ in segs:
                if n is None:
                    continue
                if offline:
                    tafsir[n] = "نص تجريبي للتفسير الميسر يظهر هنا تحت الآية ليوضح معناها بإيجاز ووضوح للمشاهد."
                else:
                    r = json.loads(fetch(f"https://api.alquran.cloud/v1/ayah/{s}:{n}/ar.muyassar"))
                    tafsir[n] = r["data"]["text"].strip()
        except Exception as e:  # noqa: BLE001
            print("tafsir unavailable, using tilawa:", e, file=sys.stderr)
            mode, tafsir = "tilawa", {}

    # one continuous audio track; scene boundaries from cumulative durations keep sync exact
    lst = os.path.join(work, "a.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in files)
    voice = os.path.join(work, "voice.wav")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "2", voice])
    cum, bounds = 0.0, [0]
    for p in files:
        cum += duration(p)
        bounds.append(round(cum * FPS))
    bounds[-1] += FPS // 2  # small breath before the outro

    images = []
    for j, (kind, txt, n, _) in enumerate(segs):
        body = txt if kind == "basmala" else f"{txt} ﴿{str(n).translate(AR)}﴾"
        img = frame(name, body, rec["name"], mode, tafsir.get(n), feat if mode == "feature" else None,
                    basmala_only=(kind == "basmala"))
        p = os.path.join(work, f"f{j:02d}.png")
        img.save(p)
        images.append(p)

    black = os.path.join(work, "black.png")
    Image.new("RGB", (W, H), (0, 0, 0)).save(black)
    scenes = []
    for j, p in enumerate(images):
        n = bounds[j + 1] - bounds[j]
        prev = images[j - 1] if j else black
        tmp, out = os.path.join(work, f"s{j:02d}.tmp.mp4"), os.path.join(work, f"s{j:02d}.mp4")
        fc = (f"[0]format=yuv420p,loop=-1:1,trim=end_frame={XF},setpts=N/{FPS}/TB[a];"
              f"[1]format=yuv420p,loop=-1:1,trim=end_frame={n + XF},setpts=N/{FPS}/TB[b];"
              f"[a][b]xfade=transition=fade:duration={XF / FPS:.4f}:offset=0,trim=end_frame={n}[v]")
        run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", prev, "-framerate", str(FPS), "-i", p,
             "-filter_complex", fc, "-map", "[v]", *ENC, tmp])
        os.replace(tmp, out)
        scenes.append(out)
    scenes.append(os.path.join(ROOT, "brand", "outro.mp4"))

    vl = os.path.join(work, "v.txt")
    with open(vl, "w") as f:
        f.writelines(f"file '{p}'\n" for p in scenes)
    silent = os.path.join(work, "video.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", vl, "-c", "copy", silent])
    total = duration(silent)

    os.makedirs(out_dir, exist_ok=True)
    stem = day.isoformat()
    final, tmp = os.path.join(out_dir, stem + ".mp4"), os.path.join(out_dir, stem + ".tmp.mp4")
    run(["ffmpeg", "-y", "-i", silent, "-i", voice, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", "-movflags", "+faststart", tmp])
    os.replace(tmp, final)

    span = f"الآية {str(a).translate(AR)}" if a == b else f"الآيات {str(a).translate(AR)}–{str(b).translate(AR)}"
    first = segs[1][1] if segs[0][0] == "basmala" and len(segs) > 1 else segs[0][1]
    hook = " ".join(first.split()[:9]) + (" …" if len(first.split()) > 9 else "")
    lines = [f"﴿{hook}﴾", "", f"سورة {name} · {span}", f"بصوت القارئ {rec['name']}"]
    if mode == "tafsir":
        lines.append("مع التفسير الميسر")
    lines += ["", "📖 مسطور: القرآن الكريم — مصحف بلا إعلانات ولا حساب، يعمل دون إنترنت",
              "حمّله مجاناً من App Store (الرابط في البايو)", "", cfg["hashtags"]]
    meta = {"date": stem, "day_index": i, "mode": mode, "surah": s, "from": a, "to": b,
            "reciter": rec["name"], "duration": round(total, 2), "file": stem + ".mp4",
            "caption": "\n".join(lines)}
    with open(os.path.join(out_dir, stem + ".json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--date")
    ap.add_argument("--offline-test", action="store_true")
    args = ap.parse_args()
    riyadh = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()
    build(args.out, datetime.date.fromisoformat(args.date) if args.date else riyadh, args.offline_test)
