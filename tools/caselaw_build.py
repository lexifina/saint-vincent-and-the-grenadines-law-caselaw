"""Build saint-vincent-and-the-grenadines-law-caselaw from the ECSC judgments site (judgments.eccourts.org WordPress API, category 39).

python -I tools/caselaw_build.py <repo>
One file and one commit per judgment, dated noon America/St_Vincent on the day of judgment the ECSC records.
Protected matters (children, family, adoption, sexual offences, anonymised parties) are left out."""
import json, os, re, sys, subprocess, datetime, html as H, unicodedata, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COURT = {6: ("court-of-appeal", "Eastern Caribbean Court of Appeal"), 97: ("privy-council", "Judicial Committee of the Privy Council"),
         483: ("caribbean-court-of-justice", "Caribbean Court of Justice"),
         91: ("industrial-court", "Industrial Court"), 7: ("high-court", "High Court of Justice of Saint Vincent and the Grenadines")}
PROTECTED_TITLE = re.compile(
    r"(?i)\b(child|children|minor|juvenile|infant|adoption|paternity|affiliation|legitimacy|custody|guardian(?:ship)?|divorce|matrimonial|family|maintenance|"
    r"sexual|rape|incest|carnal|buggery|indecent|mental health|in camera|anonymi[sz]ed)\b")
# anonymised parties (case-sensitive): "The State v A.R", "J.A. v ...", "The State v RV", "Re X"
ANON = re.compile(r"(?:^|\bv\.?\s+)(?:[A-Z]\.\s?){1,3}(?=\s+v\b|\s*$|\s+[A-Z][a-z])(?!\s*[A-Z][a-z]+\s+(?:&|Co|Ltd|Limited|Inc|Charles|Whitchurch))"
                  r"|\bv\.?\s+[A-Z]{1,3}\s*$|\bv\.?\s+(?:[A-Z]\.?\s?){1,3}$|^[A-Z]{1,3}\s+v\b|^(?:Re|In re)\s+[A-Z]\b")
PROTECTED_HEAD = re.compile(
    r"(?i)((?:SVG)[HM]?(?:FM|MT|FC|AD|JV)|family\s+(?:division|proceedings|court)|matrimonial|divorce|custody\s+of\s+(?:the|a|his|her)\s+(?:child|minor|infant)|adoption|"
    r"Children\s+(?:and Young Persons|\(Care and Adoption\))|juvenile|sexual\s+offences?|rape|incest|indecent\s+assault|"
    r"unlawful\s+sexual\s+intercourse|buggery|sexual\s+intercourse\s+with|guardianship|Mental\s+Health\s+Act|in\s+camera|anonymi[sz]ed)")


DATE_FIX = {}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:80].strip("-") or "untitled"


def text_of(rendered):
    s = re.sub(r"<br\s*/?>", "\n", rendered)
    s = re.sub(r"</p>\s*<p[^>]*>", "\n\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = H.unescape(s).replace("\r", "")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip() + "\n"


def same_surname(title):
    parts = re.split(r"(?i)\s+v\.?\s+", title)
    if len(parts) != 2:
        return False
    a = re.findall(r"[A-Za-z'-]{3,}", parts[0]); b = re.findall(r"[A-Za-z'-]{3,}", parts[1])
    if not a or not b or re.match(r"(?i)(the|attorney|ag|state|queen|regina|director|commissioner)", parts[1].strip()):
        return False
    return a[-1].lower() in [x.lower() for x in b[:4]] and a[-1].lower() not in ("ltd", "limited", "inc", "company", "vincent", "grenadines")


def git_when(d, seq):
    t = int(datetime.datetime(d.year, d.month, d.day, 16, 0, tzinfo=datetime.timezone.utc).timestamp())
    if t < 0:
        t = 16 * 3600 + seq
    return f"{t} -0400"


def main():
    repo = sys.argv[1]
    posts = json.load(open(os.path.join(ROOT, "caselaw", "posts.json"), encoding="utf-8"))
    global PDFS
    pp = os.path.join(ROOT, "caselaw", "pdfs.json")
    PDFS = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else {}
    held, rows = [], []
    for p in posts:
        title = re.sub(r"\s+", " ", H.unescape(p["title"]["rendered"])).strip()
        acf = p.get("acf") or {}
        court = next((COURT[c] for c in (97, 483, 6, 91, 7) if c in p["categories"]), None)
        if not court:
            held.append((p["link"], title, "not a judgment category (digest or other)")); continue
        text = text_of(p["content"]["rendered"])
        dn = acf.get("date_new") or ""
        m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", dn.strip())
        if not m:
            held.append((p["link"], title, "no day of judgment recorded")); continue
        d = datetime.date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        basis = "day of judgment the ECSC records for it"
        if p["link"] in DATE_FIX:  # the site records a placeholder day; the judgment states its own date
            d = DATE_FIX[p["link"]]; basis = "date written at the end of the judgment (the site records 1 January)"
        if PROTECTED_TITLE.search(title) or ANON.search(title) or same_surname(title) or PROTECTED_HEAD.search(text[:4000]) \
                or re.search(r"(?i)SVG[HM]?(?:FM|MT|FC|AD|JV)", acf.get("case_number") or ""):
            held.append((p["link"], title, "protected matter (child, family, adoption, sexual offence or anonymised parties)")); continue
        src = "ECSC judgments site text (HTML)"
        if len(text) < 1500:
            pi = PDFS.get(p["link"], {})
            if pi.get("chars", 0) > 300 * pi.get("pages", 1):
                import pymupdf
                text = "\n".join(pg.get_text() for pg in pymupdf.open(os.path.join(ROOT, pi["file"])))
                text = re.sub(r"[ \t]+\n", "\n", text).strip() + "\n"
                src = "PDF text layer"
            else:
                why = ("the PDF is page scans with no text layer (not OCRed)" if "chars" in pi else
                       "the site serves no text and its PDF link does not resolve")
                held.append((p["link"], title, why)); continue
        rows.append(dict(d=d, basis=basis, title=title, court=court, text=text, link=p["link"],
                         pdf=acf.get("doc_vew") or PDFS.get(p["link"], {}).get("pdf") or "",
                         case=(acf.get("case_number") or "").strip(), id=p["id"], src=src))
    rows.sort(key=lambda r: (r["d"], r["court"][0], r["title"]))
    # append mode: keep what main already holds (and anything removed from it on purpose); add only new decisions
    parent = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", "main"], capture_output=True, text=True).stdout.strip()
    used = set()
    if parent:
        lg = subprocess.run(["git", "-C", repo, "log", "--format=%(trailers:key=Source,valueonly,separator=%x0A)", "main"],
                            capture_output=True, text=True, encoding="utf-8").stdout
        have = {x.strip() for x in lg.split("\n") if x.strip()}
        rows = [r for r in rows if r["link"] not in have]
        used = set(subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout.split())
    p = subprocess.Popen(["git", "-C", repo, "fast-import", "--quiet", "--done"], stdin=subprocess.PIPE)
    w = p.stdin

    def data(b):
        w.write(f"data {len(b)}\n".encode()); w.write(b); w.write(b"\n")
    for seq, r in enumerate(rows):
        path = f"{r['court'][0]}/{r['d'].year}/{r['d'].isoformat()}-{slug(r['title'])}.md"
        k = 2
        while path in used:
            path = f"{r['court'][0]}/{r['d'].year}/{r['d'].isoformat()}-{slug(r['title'])}-{k}.md"; k += 1
        used.add(path)
        body = (f"{r['title']}, {r['court'][1]}, as the Eastern Caribbean Supreme Court publishes it on its judgments site.\n"
                f"" + ("The text is the site's own text of the judgment, as served; it is not checked against the PDF." if r["src"].startswith("ECSC") else "The text is the text layer of the PDF the site links.") + "\n\n"
                f"Kind: judgment\nCourt: {r['court'][1]}\n" + (f"Case-number: {r['case']}\n" if r['case'] else "") +
                f"Decided: {r['d'].isoformat()}\nIn-force: {r['d'].isoformat()}\nIn-force-basis: {r['basis']}\n"
                f"Text-source: {r['src']}\nSource: {r['link']}\n" + (f"Source-pdf: {r['pdf']}\n" if r['pdf'] else ""))
        msg = f"{r['title']}: {r['court'][1]}, judgment of {r['d'].isoformat()}\n\n{body}"
        when = git_when(r["d"], seq)
        email = f"{r['court'][0]}@eccourts.org.invalid"
        w.write(b"commit refs/heads/main\n")
        w.write(f"author {r['court'][1]} <{email}> {when}\ncommitter Lexifina <saint-vincent-and-the-grenadines-law@lexifina.com> {when}\n".encode("utf-8"))
        data(msg.encode("utf-8"))
        if seq == 0 and parent:
            w.write(f"from {parent}\n".encode())
        hdr =f"# {r['title']}\n\n{r['court'][1]}, {r['d'].isoformat()}\nSource: {r['link']}\n\n"
        w.write(f"M 100644 inline {path}\n".encode()); data((hdr + r["text"]).encode("utf-8"))
        w.write(b"\n")
    w.write(b"done\n"); w.close(); p.wait()
    json.dump(held, open(os.path.join(ROOT, "caselaw", "held.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    import collections
    print(f"committed {len(rows)}; held {len(held)}", collections.Counter(h[2][:30] for h in held),
          collections.Counter(r["court"][0] for r in rows), rows[0]["d"] if rows else None, rows[-1]["d"] if rows else None)


if __name__ == "__main__":
    main()
