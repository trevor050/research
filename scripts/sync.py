#!/usr/bin/env python3
"""Rebuild this mirror from the Honorly Research site build.

Usage: python3 scripts/sync.py [path-to-honorly-research]
Run `bun run build` in the honorly-research repo first. Only published papers are
in its dist/, so nothing held back can leak here.
"""
import json, os, re, sys

SRC = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/codeprojects/honorly-research")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://research.honorlyai.com"

manifest = json.load(open(os.path.join(SRC, "dist", "publications.json")))
papers = sorted(manifest["papers"], key=lambda p: p["date"], reverse=True)

dois = {}
for fn in os.listdir(os.path.join(SRC, "src", "content", "papers")):
    m = re.search(r'^doi:\s*"?([^"\n]+)"?', open(os.path.join(SRC, "src", "content", "papers", fn)).read(), re.M)
    if m:
        dois[fn.rsplit(".", 1)[0]] = m.group(1).strip()

pdf_dir = os.path.join(SRC, "public", "pdf")
rows = []
for p in papers:
    slug, date = p["id"], p["date"][:10]
    body = open(os.path.join(SRC, "dist", slug, "index.md")).read()
    # Drop the export's own title/URL/byline header; we write a fuller one.
    lines = body.split("\n")
    i = 0
    if lines and lines[0].startswith("# "):
        i = 1
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith("https://") or " · " in lines[i][:60]):
        i += 1
    rest = "\n".join(lines[i:]).strip() + "\n"
    canonical = f"{SITE}/{slug}/"
    doi = dois.get(slug)
    meta = [f"**Author:** {', '.join(p['authors'])} ([ORCID 0009-0006-5083-3555](https://orcid.org/0009-0006-5083-3555))",
            f"**Published:** {date} by [Honorly Research]({SITE}/)",
            f"**Type:** {p.get('kind', 'report').capitalize()}" + (f" · {p['program']}" if p.get("program") else ""),
            f"**Original:** {canonical}"]
    if doi:
        meta.append(f"**DOI:** [{doi}](https://doi.org/{doi})")
    if p.get("kind") == "report":
        meta.append(f"**PDF:** {SITE}/pdf/{slug}.pdf")
    head = f"# {p['title']}\n\n" + "  \n".join(meta) + "\n\n"
    note = f"\n---\n\nThis is a full-text mirror of [{p['title']}]({canonical}), by Trevor Rosato, published by Honorly Research. Figures and interactive elements are on the original page. Index of all papers: [github.com/trevor050/research](https://github.com/trevor050/research).\n"
    open(os.path.join(ROOT, "papers", f"{slug}.md"), "w").write(head + rest + note)
    rows.append((date, p, slug, doi))

out = ["# Research by Trevor Rosato", "",
       "Full-text mirror of everything Trevor Rosato has published through [Honorly Research](https://research.honorlyai.com), the research arm of [HonorlyAI](https://honorlyai.com), where he is co-founder and CTO. Each paper links to its original page, and its DOI where one exists.", "",
       "Trevor Rosato: [trevorrosato.com](https://trevorrosato.com/about) · [ORCID](https://orcid.org/0009-0006-5083-3555) · [Google Scholar](https://scholar.google.com/citations?user=-bCXKowAAAAJ) · [GitHub](https://github.com/trevor050)", "",
       f"## Papers ({len(rows)})", "",
       "| Date | Title | Type | Links |", "|---|---|---|---|"]
for date, p, slug, doi in rows:
    links = f"[full text](papers/{slug}.md) · [original]({SITE}/{slug}/)" + (f" · [DOI](https://doi.org/{doi})" if doi else "")
    out.append(f"| {date} | **{p['title']}**<br>{p['dek']} | {p.get('kind','report').capitalize()} | {links} |")
out += ["", "## Mathematics", "", "- **Fixed-Degree Moduli of Surjective Keller Maps: Ramification Torelli, Collision Geometry, and Rigidity of One-Slot Frames** (preprint, 2026). Full text and exact SymPy verifiers: [trevor050/fixed-degree-keller-moduli](https://github.com/trevor050/fixed-degree-keller-moduli) · [DOI 10.5281/zenodo.21463528](https://doi.org/10.5281/zenodo.21463528)"]
out += ["", "## Code", "",
        "- [steerscan](https://github.com/trevor050/steerscan): detector for adversarially optimized images aimed at vision-language models (PyPI).",
        "- [inkling-tps](https://github.com/trevor050/inkling-tps): llama.cpp patch series for running Inkling 2 Mini on a 12 GB GPU.",
        "- [grader-mode](https://github.com/trevor050/grader-mode): evaluation-awareness experiments.",
        "- [ulm-ml](https://github.com/trevor050/ulm-ml): scratch experiments, one folder each, with a verdict on each.", "",
        "## Citing", "",
        "Cite the original page or the DOI. A `CITATION.cff` file is included. Text is © Trevor Rosato / HonorlyAI, mirrored here so the full text is easy to reach.", ""]
open(os.path.join(ROOT, "README.md"), "w").write("\n".join(out))
print(f"mirrored {len(rows)} papers")
