import pathlib
p = pathlib.Path(r"D:\Master thesis\Adaptive remeshing\docs\supervisor_reports\2026-12-14_case3_method_c_detailed\Case_3_Method_C_Supervisor_Report_Short.tex")
caps = [
    "Figure 1: Specimen and loading (left; dots are mesh nodes) and the Method C loop with the three problem points in red (right).",
    "Figure 2: First mesh change. Left: original coarse mesh (4,671 elements). Right: first refined mesh (6,825 elements). Actual meshes from the historical run.",
    r"Figure 3: Force--displacement curves for the first transfer. Blue: coarse mesh. Red: refined mesh. The square and cross at 0.050~mm are the correct like-for-like comparison (4.26\%); the star at 0.05611~mm is the mismatched point behind the apparent 11.33\%.",
    "Figure 4: Reaction force versus applied displacement for every cycle (left), and a magnified view around Cycle~22 (right). At Cycle~21 the force is 0.457~kN; one cycle later it has collapsed to 0.036~kN at virtually the same displacement. The orange marker is a later diagnostic experiment, not part of the historical run.",
    "Figure 5: Actual damage (element-mean values) at the end of Cycle~21 (left) and during Cycle~22 (right). Bright yellow = fully cracked. In Cycle~21 a thin bridge near the right edge still connects the right part of the specimen; in Cycle~22 it has failed. Mesh unchanged; undeformed geometry.",
    "Figure 6: Damage increase from Cycle~21 to Cycle~22 (historical run). Red means newly damaged. Almost nothing changes except one small spot where the last bridge breaks --- the picture expected for genuine final fracture.",
    "Figure 7: Damage increase on the same scale. Left: historical Cycle~22 --- localised at the last bridge. Right: a later restart experiment --- damage grows almost everywhere, which is clearly a numerical artefact. The historical event does not look like the artefact.",
    "Figure 8: Corrected continuation attempt. Two steps succeed; smaller and larger next steps both fail the damage convergence check.",
    "Figure 9: Damage convergence during the continuation attempts (log scale; lower is better). Dashed line = required accuracy. Green: the one accepted step. Blue/brown: sequential attempts that approach but then deteriorate. Red: coupled attempt stuck far above the threshold. All recorded points are shown.",
]
t = p.read_text(encoding="utf-8")
for c in caps:
    t = t.replace("FIGCAP", c, 1)
t = t.replace(r"\centering Figure", r"\centering\footnotesize\itshape Figure")
p.write_text(t, encoding="utf-8")
print("restored, remaining FIGCAP:", t.count("FIGCAP"))
