"""Post today's media to Instagram through Zernio (https://docs.zernio.com).

python scripts/post_instagram.py OUT_DIR reel (--now | --at HH:MM)
    today's clip as a Reel (shared to the feed), same video and caption as TikTok.
    Log: OUT_DIR/instagram-<date>.log
python scripts/post_instagram.py OUT_DIR post (--now | --at HH:MM) [--story-gap MIN]
    today's image post, then its story MIN minutes later (default 1; a story shows no caption).
    Log: OUT_DIR/instagram-post-<date>.log

Times are Asia/Riyadh. Needs ZERNIO_API_KEY. Files are uploaded to Zernio
(presigned upload), so no third-party URL has to be fetched by Instagram.
Every log starts with "result: <status>".

Before posting, the script reads the same log from the repository's media
branch: if today's item was already scheduled or published there, it posts
nothing and keeps that log, so a rerun never posts twice.
"""
import argparse, datetime, json, os, sys, time, urllib.error, urllib.request

API = "https://zernio.com/api/v1"
RIYADH = datetime.timezone(datetime.timedelta(hours=3))
LOG = []
OK = ("scheduled", "published", "publishing", "pending", "processing", "queued", "created", "partial")
IN_FLIGHT = ("pending", "publishing", "processing", "scheduled", "queued")


def log(*a):
    line = " ".join(str(x) for x in a)
    print(line)
    LOG.append(line)


def call(method, path, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "mastoor-daily/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:2000]


def items(obj, *keys):
    if isinstance(obj, list):
        return obj
    for k in keys:
        if isinstance(obj, dict) and isinstance(obj.get(k), list):
            return obj[k]
    return []


def logged_before(name):
    """The first line of today's log on the media branch, or None."""
    repo = os.environ.get("GITHUB_REPOSITORY", "aqw8/mastoor-daily")
    url = f"https://raw.githubusercontent.com/{repo}/media/videos/{name}?t={int(time.time())}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "mastoor-daily/1.0"}), timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - missing log means not posted yet
        return None


def upload(path, ctype, key):
    size = os.path.getsize(path)
    st, pre = call("POST", "/media/presign", {"filename": os.path.basename(path), "contentType": ctype, "size": size}, key)
    if st != 200:
        raise RuntimeError(f"presign {st}: {pre}")
    with open(path, "rb") as f:
        put = urllib.request.Request(pre["uploadUrl"], data=f.read(), method="PUT", headers={"Content-Type": ctype})
    with urllib.request.urlopen(put, timeout=300) as r:
        log("upload", os.path.basename(path), r.status, f"{size} bytes")
    return pre["publicUrl"]


def when_for(today, at, now_flag, extra_min=0):
    """scheduledFor (UTC string) or None for publish-now."""
    if now_flag:
        return None
    hh, mm = map(int, at.split(":"))
    when = datetime.datetime.combine(datetime.date.fromisoformat(today), datetime.time(hh, mm), RIYADH)
    when += datetime.timedelta(minutes=extra_min)
    if when - datetime.datetime.now(RIYADH) < datetime.timedelta(minutes=10):
        log("scheduled time", when.strftime("%H:%M"), "already passed (late run): publishing now")
        return None
    return when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def create(label, content, media, platform_data, scheduled, key, account_id):
    body = {
        "content": content,
        "mediaItems": [media],
        "platforms": [{"platform": "instagram", "accountId": account_id}],
    }
    if platform_data:
        body["platforms"][0]["platformSpecificData"] = platform_data
    if scheduled:
        body["scheduledFor"] = scheduled
    else:
        body["publishNow"] = True
    st, post = call("POST", "/posts", body, key)
    if st not in (200, 201):
        raise RuntimeError(f"{label}: create post {st}: {post}")
    p = post.get("post", post) if isinstance(post, dict) else {}
    pid = p.get("_id") or p.get("id")
    status = p.get("status") or "created"
    log(label, "post", pid, "status", status, "scheduledFor", scheduled)
    if not scheduled and pid:
        c = {}
        for _ in range(18):  # follow it for up to ~3 minutes
            time.sleep(10)
            st, cur = call("GET", f"/posts/{pid}", key=key)
            c = cur.get("post", cur) if isinstance(cur, dict) else {}
            status = c.get("status", status)
            if status not in IN_FLIGHT:
                break
        log(label, "final status", status, json.dumps(c, ensure_ascii=False)[:1500])
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("kind", choices=["reel", "post"])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--now", action="store_true")
    g.add_argument("--at")
    ap.add_argument("--story-gap", type=int, default=1)
    args = ap.parse_args()
    key = os.environ.get("ZERNIO_API_KEY", "").strip()
    today = datetime.datetime.now(RIYADH).date().isoformat()
    name = f"instagram-{today}.log" if args.kind == "reel" else f"instagram-post-{today}.log"
    os.makedirs(args.out, exist_ok=True)

    before = logged_before(name)
    if before and before.split("\n", 1)[0].replace("result:", "").strip() in OK:
        print(f"{name} already on the media branch ({before.splitlines()[0]}): nothing posted")
        with open(os.path.join(args.out, name), "w") as f:
            f.write(before)
        return

    result, lines = "failed", []
    try:
        if not key:
            raise RuntimeError("ZERNIO_API_KEY secret is missing in the repository")
        st, acc = call("GET", "/accounts", key=key)
        if st != 200:
            raise RuntimeError(f"accounts {st}: {acc}")
        ig = [a for a in items(acc, "accounts", "data") if str(a.get("platform", "")).lower() == "instagram"]
        log("instagram accounts:", [(a.get("_id") or a.get("id"), a.get("username") or a.get("displayName")) for a in ig])
        if not ig:
            raise RuntimeError("no Instagram account connected in Zernio")
        account_id = ig[0].get("_id") or ig[0].get("id")

        if args.kind == "reel":
            meta = json.load(open(os.path.join(args.out, f"{today}.json")))
            url = upload(os.path.join(args.out, meta["file"]), "video/mp4", key)
            result = create("reel", meta["caption"], {"type": "video", "url": url}, {"shareToFeed": True},
                            when_for(today, args.at, args.now), key, account_id)
        else:
            meta = json.load(open(os.path.join(args.out, f"post-{today}.json")))
            post_status = story_status = "failed"
            try:
                url = upload(os.path.join(args.out, meta["post_file"]), "image/jpeg", key)
                post_status = create("image", meta["caption"], {"type": "image", "url": url}, {},
                                     when_for(today, args.at, args.now), key, account_id)
            except Exception as e:  # noqa: BLE001
                log("image ERROR", e)
            try:
                url = upload(os.path.join(args.out, meta["story_file"]), "image/jpeg", key)
                story_status = create("story", meta["caption"], {"type": "image", "url": url}, {"contentType": "story"},
                                      when_for(today, args.at, args.now, args.story_gap), key, account_id)
            except Exception as e:  # noqa: BLE001
                log("story ERROR", e)
            good = [s not in ("failed", "error") for s in (post_status, story_status)]
            result = post_status if all(good) else ("partial" if any(good) else "failed")
            lines = [f"post: {post_status}", f"story: {story_status}"]
    except Exception as e:  # noqa: BLE001
        log("ERROR", e)
    finally:
        with open(os.path.join(args.out, name), "w") as f:
            f.write("\n".join([f"result: {result}"] + lines + LOG) + "\n")
    sys.exit(0 if result in OK else 1)


if __name__ == "__main__":
    main()
