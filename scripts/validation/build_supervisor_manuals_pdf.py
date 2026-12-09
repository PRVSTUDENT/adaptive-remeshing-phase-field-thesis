# -*- coding: utf-8 -*-
"""
Generate & compile the 4 editable LaTeX (.tex) + PDF manuals under
release/Adaptive_Remeshing_PFF/manuals/:
  1. Installation_Manual.pdf
  2. User_Manual.pdf
  3. Technical_Manual.pdf
  4. Benchmark_Manual.pdf

All parameters, hole coordinates, length scales, and CLI commands are taken
strictly from the verified executed benchmark decks and tested runner.
"""
import hashlib
import os
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAN_DIR = os.path.join(REPO_ROOT, "release", "Adaptive_Remeshing_PFF", "manuals")
os.makedirs(MAN_DIR, exist_ok=True)

PREAMBLE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{amsmath,amssymb}
\usepackage{booktabs}
\usepackage{hyperref}
\usepackage{listings}
\usepackage{xcolor}
\lstset{
  basicstyle=\ttfamily\small,
  backgroundcolor=\color{gray!10},
  frame=single,
  breaklines=true
}
\hypersetup{colorlinks=true,linkcolor=blue!60!black,urlcolor=blue!60!black}
"""

INSTALLATION_TEX = PREAMBLE + r"""
\title{\textbf{Adaptive\_Remeshing\_PFF --- Installation Manual}\\
\large Supervisor Review Candidate (TU Bergakademie Freiberg, IMFD)}
\author{Pruthvi Raj V. --- Master Thesis Software Distribution}
\date{December 9, 2026}
\begin{document}
\maketitle
\tableofcontents
\section{Supported Platforms and Verified Toolchain}
\begin{itemize}
  \item \textbf{Operating Systems:} Linux (Rocky Linux 8 / Debian 13, verified on Compute Cluster 2019 \texttt{mlogin01}/\texttt{mnode098} and university workstation \texttt{imfd026}) and Windows 10/11 (offline visualization, verification, and local packaging).
  \item \textbf{Python:} Python 3.11--3.13 (tested with Python 3.11.7 on HPC and Python 3.13.5 on Windows).
  \item \textbf{Python Packages:} \texttt{numpy} ($\ge 1.24$), \texttt{scipy} ($\ge 1.11$), \texttt{matplotlib} ($\ge 3.8$).
  \item \textbf{Finite Element Solver (Required only for live solver runs):} Official Abaqus/Standard 2023 or 2025 with compatible Intel Fortran Classic (\texttt{ifort 2021.13.0} verified on Compute Cluster 2019; \texttt{ifort 2021.5.0} verified on \texttt{imfd026}) and institutional TU Bergakademie Freiberg FlexNet academic license (\texttt{license4.imfd.tu-freiberg.de}).
  \item \textbf{Animation Encoding:} \texttt{ffmpeg} on \texttt{PATH} (verified with FFmpeg 9.0.1 for H.264 \texttt{yuv420p} MP4 output).
\end{itemize}
\section{Python Environment Setup}
\begin{lstlisting}[language=bash]
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
\end{lstlisting}
\section{Environment Verification}
Run the built-in self-check from inside the extracted \texttt{Adaptive\_Remeshing\_PFF/} directory (no access to the development repository is required):
\begin{lstlisting}[language=bash]
python run_benchmark.py --check-env
\end{lstlisting}
Verify that \texttt{standalone\_core.portable\_state\_transfer} reports \texttt{"OK"} and that \texttt{numpy}, \texttt{scipy}, \texttt{matplotlib}, and \texttt{ffmpeg} are detected. Offline visualization and reference reproduction (\texttt{--mode verify-offline}) execute without Abaqus or Fortran.
\section{Abaqus and Fortran Setup on Linux HPC}
\begin{lstlisting}[language=bash]
module load intel/2024.2.0 gcc/11.4.0 python/gcc/11.4.0/3.11.7 abaqus/2023
which abaqus ifort python3
\end{lstlisting}
If \texttt{abaqus} is absent from \texttt{PATH}, pass \texttt{--abaqus-cmd /path/to/abq2023} explicitly; \texttt{run\_benchmark.py} fails closed with exit code 3 rather than returning false success.
\end{document}
"""

USER_TEX = PREAMBLE + r"""
\title{\textbf{Adaptive\_Remeshing\_PFF --- User Manual}\\
\large Running All Four Benchmarks, Visualization, and Energy Audits}
\author{Pruthvi Raj V. --- Master Thesis Software Distribution}
\date{December 9, 2026}
\begin{document}
\maketitle
\tableofcontents
\section{Quick Start (Offline Verification Without Abaqus)}
All four benchmark reference datasets can be audited and plotted immediately without a solver license:
\begin{lstlisting}[language=bash]
python run_benchmark.py --check-env
python run_benchmark.py --benchmark all --mode verify-offline --workdir ./outputs_all --dpi 160 --fps 2
\end{lstlisting}
The command writes per-case \texttt{visualization\_manifest.json} files, mesh $h/\ell_0$ frames, element-averaged phase-field damage contours, element-count evolution plots, computational-cost bar charts, energy-balance plots, and playable H.264 MP4 animations. Its return status explicitly distinguishes \texttt{COMPLETE} from \texttt{PARTIAL\_REFERENCE\_AVAILABILITY} (for example, where historical \texttt{Case\_2} and \texttt{Case\_4} archives lacked \texttt{uel\_energy\_balance.csv}). Passing \texttt{--strict-complete} exits with code 10 whenever any artifact is missing.
\section{Selecting Benchmarks and Implementation Variants}
\begin{itemize}
  \item \texttt{--benchmark Case\_1}: Mode-I single-edge-notched plate ($1\times 1\;\text{mm}$).
  \item \texttt{--benchmark Case\_2}: Mode-I edge-notched plate with off-axis hole at $(0.65, 0.65)\;\text{mm}$.
  \item \texttt{--benchmark Case\_3 --implementation historical}: Preserved historical full-fracture adaptive workflow (\texttt{1425070}, \texttt{1425369}/\texttt{1425778}, UEL \texttt{f42\_mixed\_uel\_historical.for}).
  \item \texttt{--benchmark Case\_3 --implementation improved}: Constrained PDAS Package 304 UEL (\texttt{f42\_mixed\_uel\_v3\_r2\_constrained.for}) and incremental-DOF restart UEL (\texttt{f42\_mixed\_uel\_v3\_r2\_incr\_u.for}, verified in job \texttt{1426917}).
  \item \texttt{--benchmark Case\_4}: Seven-hole plate ($1\times 1\;\text{mm}$, internal repository ID \texttt{Case\_5}).
\end{itemize}
\section{Live Solver Execution Commands}
\begin{lstlisting}[language=bash]
python run_benchmark.py --benchmark Case_1 --mode adaptive --cpus 1 --workdir ./work_case1
python run_benchmark.py --benchmark Case_2 --mode adaptive --cpus 1 --workdir ./work_case2
python run_benchmark.py --benchmark Case_3 --implementation historical --mode adaptive --cpus 1 --workdir ./work_case3_hist
python run_benchmark.py --benchmark Case_3 --implementation improved --mode adaptive --cpus 1 --workdir ./work_case3_impr
python run_benchmark.py --benchmark Case_4 --mode adaptive --cpus 1 --workdir ./work_case4
\end{lstlisting}
Optional overrides include \texttt{--abaqus-cmd <path>} and \texttt{--uel <path>}. Serial \texttt{--cpus 1} is the default reference configuration.
\section{Standalone Automated Visualization Pipeline}
\begin{lstlisting}[language=bash]
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs --dpi 200 --fps 4
python visualization/generate_all_visualizations.py --benchmark Case_3 --source reference --output-dir ./outputs_c3 --normalize-energy --no-mesh-overlay
\end{lstlisting}
\section{Diagnostics and Failure Codes}
\begin{itemize}
  \item Exit 2: Missing Python dependency or invalid CLI arguments.
  \item Exit 3: Abaqus executable not found on \texttt{PATH} (fail-closed; no placeholder success).
  \item Exit 5/6: Missing configured UEL or input deck.
  \item Exit 10: \texttt{--strict-complete} requested while historical reference gaps exist.
\end{itemize}
\end{document}
"""

TECHNICAL_TEX = PREAMBLE + r"""
\title{\textbf{Adaptive\_Remeshing\_PFF --- Technical Manual}\\
\large Phase-Field Fracture Formulation, Conformal Remeshing, State Transfer, and Energy Accounting}
\author{Pruthvi Raj V. --- Master Thesis Software Distribution}
\date{December 9, 2026}
\begin{document}
\maketitle
\tableofcontents
\section{Phase-Field Fracture Formulation}
The implementation solves the coupled quasi-static brittle phase-field fracture problem in 2D plane strain with displacement $\mathbf{u}(\mathbf{x})$ and scalar phase field $d(\mathbf{x}) \in [0,1]$ ($d=0$ intact, $d=1$ fully broken), using the Miehe spectral tension-compression split of elastic strain energy $\psi_e^+(\boldsymbol{\varepsilon})$, residual stiffness $k_{\mathrm{res}} = 10^{-7}$, critical energy release rate $G_c$, and regularization length scale $\ell_0$:
\[
  \Pi(\mathbf{u}, d) = \int_\Omega \left[ \left((1-d)^2 + k_{\mathrm{res}}\right)\psi_e^+(\boldsymbol{\varepsilon}) + \psi_e^-(\boldsymbol{\varepsilon}) \right]\,\mathrm{d}\Omega + \int_\Omega \frac{G_c}{2\ell_0}\left( d^2 + \ell_0^2 \|\nabla d\|^2 \right)\,\mathrm{d}\Omega.
\]
\section{Versioned Fortran UEL Implementations}
Three cleanly separated Fortran user-element implementations reside in \texttt{uel/}:
\begin{enumerate}
  \item \texttt{f42\_mixed\_uel\_historical.for} (SHA-256 \texttt{CE8D5EDC...}): Historical staggered/history-field Q4/T3 UEL used in the completed full-fracture benchmark campaigns (\texttt{Case\_1}, \texttt{Case\_2}, \texttt{Case\_3} \texttt{1425070}/\texttt{1425369}/\texttt{1425778}, and \texttt{Case\_4}/\texttt{Case\_5}).
  \item \texttt{f42\_mixed\_uel\_v3\_r2\_constrained.for} (Package 304, SHA-256 \texttt{DF936C9F...}): Coupled constrained PDAS active-set UEL enforcing signed nodal multipliers, lower/upper box bounds $d_{\mathrm{lb}} \le d \le 1$, monotone Gauss-point history $H \ge 0$, and LOP2 commit/rollback verification.
  \item \texttt{f42\_mixed\_uel\_v3\_r2\_incr\_u.for} (R6 \texttt{INCR\_U\_MODE}, SHA-256 \texttt{244B5A2C...}): Uniform \texttt{VARIABLES=34} across \texttt{U11}/\texttt{U13}/\texttt{U5} initializing $\mathbf{u}_{\mathrm{total}}=\mathbf{u}_{\mathrm{base}}+\Delta\mathbf{u}$, $d_{\mathrm{total}}=d_{\mathrm{base}}+\Delta d$, and $\lambda_{\mathrm{total}}=\lambda_{\mathrm{base}}+\Delta\lambda$ so fixed-load Hold executes at $\Delta u_2 = 0$ without unloading/reloading (verified in live Abaqus job \texttt{1426917} to $+8.503\times 10^{-14}\%$ force identity in 1 iteration).
\end{enumerate}
\section{Conformal Remeshing and Isoparametric State Transfer}
\begin{itemize}
  \item \textbf{Causal Refinement:} Marked elements are driven strictly by the measured donor phase-field state at cutoff $t_k$ ($d \ge 0.5$ envelope with conformal transition elements, preserving holes and slit flanks; zero future-frame information).
  \item \textbf{State Transfer:} \texttt{src/isoparametric\_gp\_transfer.py} (SHA-256 \texttt{6B421EB1...}) maps Gauss-point history $H$ via exact donor-host parent-coordinate inversion and convex clamping without interpolating across holes or crack flanks.
  \item \textbf{Resolved-Zone Buffer Criterion:} Local element size $h \le \ell_0/2$ in the active fracture process zone prevents coarse-to-fine Bourdin toughness jumps ($1 + h/(2\ell_0)$), reducing offline coupled fixed-load Hold force discontinuity on Case 3 from $-12.04\%$ to $-0.5076\%$.
\end{itemize}
\section{Chronological Energy Accounting (\texttt{CASE3-ENERGY-01 OPEN})}
Incremental external work preserves signed RIKS displacement increments:
\[
  \Delta W_{\mathrm{ext},i} = \frac{1}{2}\left(RF_{2,i} + RF_{2,i-1}\right)\left(u_{2,i} - u_{2,i-1}\right), \qquad r_i = \Delta W_{\mathrm{ext},i} - \Delta E_{\mathrm{total},i},
\]
with cumulative signed residual $\sum r_i$, accumulated absolute residual $\sum |r_i|$, and explicit tracking of $E_{\mathrm{total}} - E_{\mathrm{initial}}$ for nonzero-initial restarts. \texttt{CASE3-ENERGY-01} remains explicitly \textbf{OPEN}: live Control-A job \texttt{1426917} exhibited a systematic positive Advance discrepancy ($+0.0002537\;\text{kNmm}$, $1.90\%$ of absolute Advance work, $0.177\%$ of terminal total energy, continuous chain closure error $0.0$).
\end{document}
"""

BENCHMARK_TEX = PREAMBLE + r"""
\title{\textbf{Adaptive\_Remeshing\_PFF --- Benchmark Manual}\\
\large Verified Geometries, Executed Parameters, and Reference Results for Cases 1--4}
\author{Pruthvi Raj V. --- Master Thesis Software Distribution}
\date{December 9, 2026}
\begin{document}
\maketitle
\tableofcontents
\section{Authoritative Four-Benchmark Summary}
All parameters below were verified directly against the executed Abaqus \texttt{.inp} files and mesh generators (closing \texttt{RELEASE-G01} and \texttt{RELEASE-G02}).

\begin{table}[h!]
\centering
\small
\begin{tabular}{@{}llllll@{}}
\toprule
\textbf{Release ID} & \textbf{Internal ID} & \textbf{Domain (mm)} & \textbf{$E$ / $\nu$} & \textbf{$G_c$ (kN/mm)} & \textbf{$\ell_0$ (mm)} \\
\midrule
\texttt{Case\_1} & \texttt{Case\_1} & $1.0\times 1.0$, notch $a=0.5, y=0.5$ & $210$ / $0.30$ & $0.00270$ & $0.0075$ \\
\texttt{Case\_2} & \texttt{Case\_2} & $1.0\times 1.0$, notch + hole $(0.65,0.65), r=0.10$ & $210$ / $0.30$ & $0.00270$ & $0.0075$ \\
\texttt{Case\_3} & \texttt{Case\_3} & $65\times 120$, notch $a=10, y=70$ + 3 holes & $210$ / $0.30$ & $0.00228^\dagger$ & $0.2850^\dagger$ \\
\texttt{Case\_4} & \texttt{Case\_5} & $1.0\times 1.0$, 7 circular holes (3 large, 4 small) & $210$ / $0.30$ & $0.00270$ & $0.0080$ \\
\bottomrule
\end{tabular}
\caption{Verified benchmark parameters ($k_{\mathrm{res}}=10^{-7}$, thickness $1\;\text{mm}$, plane strain). $^\dagger$Historical conventional job \texttt{1425066} used $\ell_0=0.150\;\text{mm}, G_c=0.00270\;\text{kN/mm}$; all historical adaptive (\texttt{1425070}/\texttt{1425369}/\texttt{1425778}) and improved constrained/incremental runs use $\ell_0=0.285\;\text{mm}, G_c=0.00228\;\text{kN/mm}$.}
\end{table}

\section{Case\_1: Mode-I Single-Edge-Notched Plate}
Six authentic adaptive cycle field snapshots (\texttt{case1\_cycle0..5.json}), conventional energy decomposition (\texttt{uel\_energy\_balance.csv}), computational cost comparison ($1.31\times$ walltime / $1.40\times$ CPU speedup on 1-CPU HPC), and adaptive animation (\texttt{video\_case1\_geometry\_bc\_adaptive\_remesh.mp4}) are packaged under \texttt{reference\_results/Case\_1/}.

\section{Case\_2: Edge-Notched Plate with Off-Axis Hole}
Circular void centered at $(0.6500, 0.6500)\;\text{mm}$ with radius $r=0.1000\;\text{mm}$. Five authentic adaptive cycle field snapshots (\texttt{case2\_cycle0..4.json}), HPC computational cost comparison (job \texttt{1425064}: $2.61\times$ walltime / $2.82\times$ CPU speedup vs normal \texttt{1425704}), and animation are packaged under \texttt{reference\_results/Case\_2/}. Historical \texttt{uel\_energy\_balance.csv} is absent from the archive and explicitly labeled missing.

\section{Case\_3: Notched Plate with Three Holes}
Three circular holes: upper pin $(20.0, 100.0)\;\text{mm}$ ($r=5.0\;\text{mm}$), central void $(36.5, 51.0)\;\text{mm}$ ($r=10.0\;\text{mm}$), lower pin $(20.0, 20.0)\;\text{mm}$ ($r=5.0\;\text{mm}$).
\begin{itemize}
  \item \textbf{Historical Successful Campaigns:} Narrow-band 54-cycle full severance (\texttt{1425070}) and expanded-band 60-cycle severance (\texttt{1425369}/\texttt{1425778}), preserved separately under \texttt{benchmarks/Case\_3/historical\_successful/} with historical cycle energy CSVs and comparison video.
  \item \textbf{Improved Constrained \& Incremental Variant:} Live Abaqus job \texttt{1426917.mmaster02} verified $+8.503\times 10^{-14}\%$ Step-1 Hold force identity, 301 accepted increments (0 cutbacks), all 7 frozen residual gates passed, and $+0.9430\;\text{mm}$ connected crack advance (with \texttt{INC=300} horizon cap and \texttt{CASE3-ENERGY-01 OPEN} preserved transparently). Geometrically notch-resolved donor \texttt{N0\_RES} ($R_{\mathrm{notch}}=3.0\;\text{mm}$, $10{,}643$ elements, $h/\ell_0=0.4787\le 0.5$) passed datacheck \texttt{1426933} (0 errors) and is executing solve \texttt{1426939}.
\end{itemize}

\section{Case\_4\_Seven\_Holes (Internal Repository ID: Case\_5)}
Square plate ($1.0\times 1.0\;\text{mm}$, $\ell_0=0.0080\;\text{mm}$) with seven circular holes:
\begin{itemize}
  \item Three large holes ($r=0.10\;\text{mm}$): $h_1=(0.15, 0.40)$, $h_2=(0.50, 0.55)$, $h_3=(0.85, 0.50)\;\text{mm}$.
  \item Four small holes ($r=0.05\;\text{mm}$): $h_4=(0.30, 0.60)$, $h_5=(0.70, 0.60)$, $h_6=(0.40, 0.35)$, $h_7=(0.65, 0.35)\;\text{mm}$.
\end{itemize}
Eleven authentic adaptive cycle snapshots (\texttt{case5\_cycle0..10.json}), RIKS conventional reference validation (\texttt{1425705}, $155{,}054$ elements, 430 increments), cost context (\texttt{1424423} vs local Method C), and animation are packaged under \texttt{reference\_results/Case\_4\_Seven\_Holes/}. Historical \texttt{uel\_energy\_balance.csv} is explicitly marked unavailable.
\end{document}
"""


def compile_manual(stem, tex_src):
    tex_path = os.path.join(MAN_DIR, stem + ".tex")
    with open(tex_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(tex_src)
    for pass_i in range(2):
        p = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", stem + ".tex"],
            cwd=MAN_DIR, capture_output=True, text=True,
        )
        if p.returncode != 0:
            raise RuntimeError(f"pdflatex failed for {stem} pass {pass_i+1}:\n{p.stdout[-800:]}\n{p.stderr[-400:]}")
    for ext in (".aux", ".log", ".out", ".toc"):
        aux = os.path.join(MAN_DIR, stem + ext)
        if os.path.isfile(aux):
            os.remove(aux)
    pdf_path = os.path.join(MAN_DIR, stem + ".pdf")
    h = hashlib.sha256(open(pdf_path, "rb").read()).hexdigest().upper()
    print(f"COMPILED {stem}.pdf ({os.path.getsize(pdf_path)} B) SHA256={h}")


def main():
    for stem, src in [
        ("Installation_Manual", INSTALLATION_TEX),
        ("User_Manual", USER_TEX),
        ("Technical_Manual", TECHNICAL_TEX),
        ("Benchmark_Manual", BENCHMARK_TEX),
    ]:
        compile_manual(stem, src)


if __name__ == "__main__":
    main()
