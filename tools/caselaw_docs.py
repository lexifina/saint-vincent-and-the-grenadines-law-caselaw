"""Write README.md and LICENSE into the case-law repo from the built history and caselaw/held.json.
python -I tools/caselaw_docs.py <repo>"""
import os, sys, json, subprocess, collections, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
repo = sys.argv[1]
files = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout.split()
cases = [f for f in files if f.endswith(".md") and "/" in f and not f.startswith("tools/")]
by = collections.Counter(f.split("/")[0] for f in cases)
years = sorted(int(f.split("/")[1]) for f in cases)
held = json.load(open(os.path.join(ROOT, "caselaw", "held.json"), encoding="utf8"))
posts = json.load(open(os.path.join(ROOT, "caselaw", "posts.json"), encoding="utf8"))
prot = [h for h in held if h[2].startswith("protected")]
other = [h for h in held if not h[2].startswith("protected")]
names = {"high-court": "High Court", "court-of-appeal": "Court of Appeal", "privy-council": "Privy Council",
         "caribbean-court-of-justice": "Caribbean Court of Justice", "industrial-court": "Industrial Court"}
parts = ", ".join(f"{n} {names.get(k, k)}" for k, n in by.most_common())
folders = ", ".join(f"`{k}/`" for k, _ in by.most_common())
lines = [
    "# Saint Vincent and the Grenadines: case law in git", "",
    "Judgments of the Eastern Caribbean Supreme Court in and for Saint Vincent and the Grenadines "
    "(the High Court of Justice and the Eastern Caribbean Court of Appeal), and of the Privy Council on appeal, as the "
    "Eastern Caribbean Supreme Court publishes them on "
    "[judgments.eccourts.org](https://judgments.eccourts.org/category/saint-vincent-the-grenadines/): one file and one commit per "
    "decision, dated noon America/St_Vincent on the day of judgment the court records. Private.", "",
    f"**What is in it now:** {len(cases)} decisions ({parts}), {years[0]} to {years[-1]}, under {folders}, by year. "
    f"The site lists {len(posts)} Saint Vincent and the Grenadines entries; the rest are listed below.", "",
    "The text is the court site's own text of each judgment, as its WordPress API serves it, or, where the site serves "
    "no text, the text layer of the linked PDF; no OCR is run here, and nothing is checked against the PDF. Each commit "
    "carries `Court:`, `Decided:`, `In-force:`, `Text-source:`, `Source:` and `Source-pdf:` trailers, and `Case-number:` "
    "where the site records one.", "",
    "## Left out", "",
    f"{len(prot)} protected matters are not taken: children, adoption, family and matrimonial disputes (including "
    "parties who share a surname), sexual offences and anonymised parties, judged from the title, the case number and "
    "the first page. They are not listed here.", "",
]
lines += [f"- {t} ({u}): {why}" for u, t, why in other]
lines += [
    "", "## Sources", "",
    "| Source | Kind | Notes |", "| --- | --- | --- |",
    "| [Eastern Caribbean Supreme Court, judgments](https://judgments.eccourts.org/category/saint-vincent-the-grenadines/) | "
    "Judgments (text as served, PDFs) | Read on 26 November 2026 through `/wp-json/wp/v2/posts?categories=39`; robots.txt "
    "allows all; no terms of use for the judgments were found |", "",
    "Built by `tools/caselaw_build.py` from the saved API response (`tools/caselaw_fetch.py`). Not legal advice and not "
    "an official publication. Licence: see `LICENSE`.", "",
]
open(os.path.join(repo, "README.md"), "w", encoding="utf8", newline="\n").write("\n".join(lines))
open(os.path.join(repo, "LICENSE"), "w", encoding="utf8", newline="\n").write(
    "Lexifina's own work in this repository (the arrangement, file layout, commit messages and tools) is dedicated to the "
    "public domain under CC0 1.0 Universal: https://creativecommons.org/publicdomain/zero/1.0/\n\n"
    "The judgments are court records of the Eastern Caribbean Supreme Court and the Judicial Committee of the Privy "
    "Council, copied as the ECSC publishes them at https://judgments.eccourts.org/. The site states no reuse licence for "
    "its judgments (its only terms of use, https://cms.eccourts.org/terms-of-use-for-elp, cover the E-Litigation payment "
    "gateway). They remain subject to whatever rights the courts hold in them; this repository claims none. Protected "
    "matters are excluded.\n")
os.makedirs(os.path.join(repo, "tools"), exist_ok=True)
for f in ("caselaw_fetch.py", "caselaw_build.py", "caselaw_docs.py"):
    shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(repo, "tools", f))
print(len(cases), parts, years[0], years[-1], "protected", len(prot), "other held", len(other))
