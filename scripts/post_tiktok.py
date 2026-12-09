"""Post today's clip to TikTok through Zernio (https://docs.zernio.com).

python scripts/post_tiktok.py OUT_DIR (--now | --at HH:MM)   # time is Asia/Riyadh

Needs ZERNIO_API_KEY. Uploads the file itself (presigned upload), so TikTok's
URL-ownership rule does not apply. Writes OUT_DIR/tiktok-<date>.log with the outcome.
"""
import argparse, datetime, glob, json, os, sys, time, urllib.error, urllib.request

API = "https://zernio.com/api/v1"
RIYADH = datetime.timezone(datetime.timedelta(hours=3))
LOG = []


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--now", action="store_true")
    g.add_argument("--at")
    args = ap.parse_args()
    key = os.environ.get("ZERNIO_API_KEY", "").strip()
    today = datetime.datetime.now(RIYADH).date().isoformat()
    result = "failed"
    try:
        if not key:
            raise RuntimeError("ZERNIO_API_KEY secret is missing in the repository")
        meta = json.load(open(os.path.join(args.out, f"{today}.json")))
        video = os.path.join(args.out, meta["file"])

        st, acc = call("GET", "/accounts", key=key)
        if st != 200:
            raise RuntimeError(f"accounts {st}: {acc}")
        tik = [a for a in items(acc, "accounts", "data") if str(a.get("platform", "")).lower() == "tiktok"]
        log("tiktok accounts:", [(a.get("_id") or a.get("id"), a.get("username") or a.get("displayName")) for a in tik])
        if not tik:
            raise RuntimeError("no TikTok account connected in Zernio")
        account_id = tik[0].get("_id") or tik[0].get("id")

        size = os.path.getsize(video)
        st, pre = call("POST", "/media/presign", {"filename": os.path.basename(video), "contentType": "video/mp4", "size": size}, key)
        if st != 200:
            raise RuntimeError(f"presign {st}: {pre}")
        with open(video, "rb") as f:
            put = urllib.request.Request(pre["uploadUrl"], data=f.read(), method="PUT", headers={"Content-Type": "video/mp4"})
        with urllib.request.urlopen(put, timeout=300) as r:
            log("upload", r.status, f"{size} bytes")

        body = {
            "content": meta["caption"],
            "mediaItems": [{"type": "video", "url": pre["publicUrl"]}],
            "platforms": [{"platform": "tiktok", "accountId": account_id}],
            "tiktokSettings": {"privacy_level": "PUBLIC_TO_EVERYONE", "allow_comment": True, "allow_duet": True,
                               "allow_stitch": True, "content_preview_confirmed": True, "express_consent_given": True},
        }
        if args.at:
            hh, mm = map(int, args.at.split(":"))
            when = datetime.datetime.combine(datetime.date.fromisoformat(today), datetime.time(hh, mm), RIYADH)
            if when - datetime.datetime.now(RIYADH) < datetime.timedelta(minutes=10):
                log("scheduled time", args.at, "already passed (late run): publishing now")
                args.now = True
            else:
                body["scheduledFor"] = when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if args.now:
            body["publishNow"] = True
        st, post = call("POST", "/posts", body, key)
        if st not in (200, 201):
            raise RuntimeError(f"create post {st}: {post}")
        p = post.get("post", post) if isinstance(post, dict) else {}
        pid = p.get("_id") or p.get("id")
        log("post", pid, "status", p.get("status"), "scheduledFor", body.get("scheduledFor"))
        result = p.get("status") or "created"
        if args.now and pid:
            for _ in range(18):  # follow it for up to ~3 minutes
                time.sleep(10)
                st, cur = call("GET", f"/posts/{pid}", key=key)
                c = cur.get("post", cur) if isinstance(cur, dict) else {}
                result = c.get("status", result)
                if result not in ("pending", "publishing", "processing", "scheduled", "queued"):
                    break
            log("final status", result, json.dumps(c, ensure_ascii=False)[:1500] if isinstance(cur, dict) else cur)
    except Exception as e:  # noqa: BLE001
        log("ERROR", e)
    finally:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, f"tiktok-{today}.log"), "w") as f:
            f.write(f"result: {result}\n" + "\n".join(LOG) + "\n")
    sys.exit(0 if result not in ("failed",) else 1)


if __name__ == "__main__":
    main()
# run 2026-12-07T13:11:01
