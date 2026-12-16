# Build and layout verification — in progress

The preserved original 60-page PDF is backed up at Git commit fb1373c1a7649d773225084cd268459010bde8f2 on backup/thesis-20261216-140941. The separate 71-page intermediate PDF remains unchanged (SHA-256 0ABDE19DDDE5DACA0664A438F3AF7CF1B4D90194A60E908D5FC267CA6554112E).

The current isolated draft `main-layout-revision-in-progress.pdf` is 76 pages, A4, SHA-256 D80FB377964F6029E20430AC27BB5E0294360B72EB3921801EE025DD5BB2176B. The compiled LaTeX source preserves the institutional mirrored geometry. The final log has zero overfull horizontal or vertical boxes, 105 underfull horizontal boxes, and no undefined references or citations. A Poppler word-bounding-box check found no extracted text outside the physical page; this does not verify graphics, text area, or all margins. `latexmk -g -pdf -interaction=nonstopmode -halt-on-error -outdir=../layout-build main.tex` produced an up-to-date PDF but returned exit 1 because MiKTeX reports user/administrator updates out of sync. Resolve the environment warning and establish a clean exit before final acceptance.

A previous 75-page layout draft was rendered in full at 150 dpi and viewed as overview contact sheets; selected pages were inspected at 150 dpi. Its diagrams and plot crops were checked individually. The 76-page precursor was rendered at 150 dpi and selected pages 41, 42, 53, 56, and 66 inspected in detail; the last caption-only source edits were rebuilt but the resulting PDF has not yet been rendered in full. Full page-by-page visual inspection and verification of every figure, table, margin and caption remain incomplete. Consequently this is not a publication-ready or final layout pass.

A build failed when two local compiles overlapped and could not write main.pdf; after both processes ended, a forced rebuild succeeded in creating the PDF. An earlier attempted use of unavailable placeins.sty failed; the dependency was removed and selective page breaks were used. A first bbox XML parse failed on Poppler's non-XML HTML; HTML parsing was used instead. No numerical jobs were submitted.

## Same-file update, 16 December (79-page draft)

The current working PDF remains `main-layout-revision-in-progress.pdf`, overwritten in place after rebuilding; the prior 76-page state is preserved in Git commit `fef91a0729fbcb336886aa40b1b4e6ac7b1ac96a`. Current PDF SHA-256: `B4A03191655FF079C235D888967944A28768B92C1ECFA1737C18F0B936FC41C8`. A4, 79 pages; the final log records zero overfull boxes and zero undefined references or citations, with 88 underfull hbox messages. The PDF was generated and latexmk reported targets up to date; the command still returns 1 due to MiKTeX user/administrator update mismatch. One compile initially failed on missing `\arraybackslash`; loading the standard `array` package repaired it.

The 79-page predecessor (before the final table-alignment-only edit) was rendered at 150 dpi and PDF pages 39–43 were viewed in detail; PDF page 39 was rerendered and inspected after that final edit. Full page-by-page inspection of the resulting PDF, individual plot/table audits, margin verification and resolution of the MiKTeX warning are still outstanding. Do not classify as a final layout pass.

## Second-pass build, 16 December 2026

Working PDF overwritten in place: `main-layout-revision-in-progress.pdf`; SHA-256 `31e3bbd16565c741f272145a4540d3153074827a1f4cd0711360c192f641de24`; 81 A4 pages. `latexmk -g -pdf -interaction=nonstopmode -halt-on-error -outdir=../layout-build main.tex` completed with exit 0. Final log: 0 overfull horizontal and 0 overfull vertical boxes. MiKTeX reports user/administrator updates out of sync. Page-by-page review coverage and limitations are in `THESIS_LAYOUT_INSPECTION_IN_PROGRESS.md`. The previous three-line Chapter 4 spill was eliminated by concise summary editing.

## Independent-review pass, 16 December 2026

Updated same working PDF SHA-256: `3d4927a09d84bc4c44a05b902a159f7ee06995bce8ed8a0116dce0e235a79ca8` (82 A4 pages). The LaTeX build completed with exit 0; final log text search found no overfull boxes, undefined references or citations. MiKTeX reports user/administrator updates out of sync. Changed response and energy figures were individually rendered and inspected; a new full-page visual audit was not completed. Earlier per-page notes refer to the prior 81-page PDF and must not be used as current pagination.

## Third-pass build

Working PDF SHA-256 `5d2070bb7f771b5bb3301e715110bf865d9026bb2ecc9b9033566ba73f8b39a4`; 82 A4 pages; latexmk exit 0. Final log search found no overfull boxes, undefined references or citations. MiKTeX reports user/administrator updates out of sync. The separate Case 1/2 plots, updated energy plot and residual panel were rendered and individually inspected; other pages have not all been re-inspected at high resolution. Earlier page audit entries describe prior builds and pagination.

## Final-pass working build - verification incomplete

The same working PDF SHA-256 `67bb1a384c7e9a5261936bccf920af1bba33243da601088cde3f71c19b755c8f`, 91 A4 pages, compiled with latexmk exit 0. Final log search found no overfull boxes, undefined references or citations; underfull boxes and the MiKTeX update warning remain. All 91 final pages were rendered at 80 dpi. Contact-sheet inspection covered the preceding 90-page build and selected changed pages; individual high-resolution inspection of all 91 final pages was not completed. Earlier per-page notes are for older pagination. Printed page 46 is no longer nearly empty and G0 figures precede section 4.5.

## Conclusion update

The 91-page working PDF has SHA-256 `25eb50b098c7e7b6ff6070635db858381ccda5f53998e76c532c5bb7951d12a4`. LaTeX rebuilt with exit 0; final log text search found no overfull boxes, undefined references or citations. The page containing the conclusion was rendered and inspected. Earlier statements that the entire thesis has not received final individual high-resolution review remain applicable.
