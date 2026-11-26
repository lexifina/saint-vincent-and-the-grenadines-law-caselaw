"""Fetch the Saint Vincent and the Grenadines judgments (category 39) from the ECSC judgments site's WordPress API,
then the linked PDF of every post whose site text is short. Paced; stops on 403/challenge, backs off on 429/5xx.

python -I tools/caselaw_fetch.py
Writes caselaw/posts.json, caselaw/pdfs.json, caselaw/pdf/*.pdf and appends to progress.log. Re-runnable."""
import os, sys, json, time, re, hashlib, html as H, urllib.request, urllib.error, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CL = os.path.join(ROOT, "caselaw"); PDFD = os.path.join(CL, "pdf"); os.makedirs(PDFD, exist_ok=True)
LOG = os.path.join(ROOT, "progress.log")
UA = "Mozilla/5.0 (compatible; lexifina-law-archive)"
API = "https://judgments.eccourts.org/wp-json/wp/v2/posts?categories=39&per_page=100&orderby=id&order=asc&page={}"
delay = 1.0


def log(m):
    with open(LOG, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")


def get(url):
    global delay
    for attempt in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180)
            b = r.read(); st = r.status
        except urllib.error.HTTPError as e:
            st, b = e.code, b""
        except Exception as e:
            st, b = -1, str(e).encode()
        head = b[:3000].lower()
        if st == 403 or b"just a moment" in head or b"captcha" in head or b"cf-challenge" in head:
            log(f"STOP: HTTP {st} or challenge at {url}"); sys.exit(2)
        if st == 429 or st >= 500 or st == -1:
            delay = min(120, delay * 2); log(f"backoff {delay:.0f}s: HTTP {st} {url}"); time.sleep(delay); continue
        time.sleep(delay)
        return st, b
    log(f"give up {url}"); return st, b


def text_len(rendered):
    return len(re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", rendered))).strip())


def main():
    pp = os.path.join(CL, "posts.json")
    if os.path.exists(pp):
        posts = json.load(open(pp, encoding="utf8"))
    else:
        posts, n = [], 1
        while True:
            st, b = get(API.format(n))
            if st == 400:
                break
            if st != 200:
                log(f"list page {n} HTTP {st}"); sys.exit(3)
            batch = json.loads(b)
            posts += batch
            log(f"list page {n}: {len(batch)} posts ({len(posts)} total)")
            if len(batch) < 100:
                break
            n += 1
        json.dump(posts, open(pp + ".tmp", "w", encoding="utf8"), ensure_ascii=False); os.replace(pp + ".tmp", pp)
    jp = os.path.join(CL, "pdfs.json")
    pdfs = json.load(open(jp, encoding="utf8")) if os.path.exists(jp) else {}
    import pymupdf
    todo = [p for p in posts if text_len(p["content"]["rendered"]) < 1500 and (p["link"] not in pdfs or pdfs[p["link"]].get("status") is None)]
    log(f"posts {len(posts)}; PDFs to fetch {len(todo)}")
    for i, p in enumerate(todo):
        acf = p.get("acf") or {}
        url = (acf.get("doc_vew") or acf.get("pdf_file_upload_new") or "").strip()
        if url and not url.startswith("http"):  # Magic Fields upload: a bare file name
            url = "https://judgments.eccourts.org/wp-content/files_mf/" + url
        rec = {"pdf": url}
        if url.startswith("http"):
            st, b = get(urllib.parse.quote(url, safe=":/%?=&"))
            rec["status"] = st
            if st == 200 and b[:4] == b"%PDF":
                h = hashlib.sha256(b).hexdigest(); fn = os.path.join(PDFD, h[:16] + ".pdf")
                open(fn, "wb").write(b)
                try:
                    d = pymupdf.open(fn); rec.update(pages=d.page_count, chars=sum(len(pg.get_text().strip()) for pg in d))
                except Exception:
                    rec.update(pages=0, chars=-1)
                rec.update(file="caselaw/pdf/" + h[:16] + ".pdf", sha256=h)
        pdfs[p["link"]] = rec
        json.dump(pdfs, open(jp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); os.replace(jp + ".tmp", jp)
        log(f"pdf {i + 1}/{len(todo)} {rec.get('status')} {rec.get('pages')}p {rec.get('chars')}ch {p['link']}")
    log("DONE fetch")


if __name__ == "__main__":
    main()
