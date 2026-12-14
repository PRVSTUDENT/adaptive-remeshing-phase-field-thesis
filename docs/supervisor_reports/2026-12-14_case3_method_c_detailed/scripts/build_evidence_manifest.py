"""Build Evidence_Manifest.csv for the detailed supervisor report (hashes of deliverables)."""
import csv
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main():
    rows = []
    def add(rel, kind, prov):
        p = os.path.join(BASE, rel)
        if os.path.exists(p):
            rows.append({"file": rel.replace(os.sep, "/"), "kind": kind,
                         "bytes": os.path.getsize(p), "sha256": sha(p), "provenance": prov})
        else:
            rows.append({"file": rel.replace(os.sep, "/"), "kind": kind,
                         "bytes": "MISSING", "sha256": "", "provenance": prov + " [MISSING]"})
    add("Case_3_Method_C_Supervisor_Report_Detailed.pdf", "report_pdf", "pdflatex build 2026-12-14")
    add("Case_3_Method_C_Supervisor_Report_Detailed.tex", "report_source", "editable LaTeX source")
    add("Case_3_Method_C_Supervisor_Report_Short.pdf", "prior_brief_preserved", "previous four-page PDF, unmodified")
    add("Cycle_22_Crack_Completion_Assessment.md", "assessment", "14-Dec audit synthesis")
    add("Supervisor_Discussion_Summary.md", "summary", "14-Dec synthesis")
    for f in sorted(os.listdir(os.path.join(BASE, "figures"))):
        if f.endswith((".pdf", ".png")):
            add(os.path.join("figures", f), "figure", "scripts/make_*.py from archived/audited data")
    for f in sorted(os.listdir(os.path.join(BASE, "tables"))):
        add(os.path.join("tables", f), "table", "analysis scripts (see Appendix A)")
    for f in sorted(os.listdir(os.path.join(BASE, "data"))):
        add(os.path.join("data", f), "extracted_data", "read-only remote ODB audit 2026-12-14")
    for f in sorted(os.listdir(os.path.join(BASE, "scripts"))):
        if f.endswith(".py"):
            add(os.path.join("scripts", f), "script", "reproducible extraction/analysis/plotting")
    out = os.path.join(BASE, "Evidence_Manifest.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "kind", "bytes", "sha256", "provenance"])
        w.writeheader()
        w.writerows(rows)
    print("manifest rows=%d -> %s" % (len(rows), out))


if __name__ == "__main__":
    main()
