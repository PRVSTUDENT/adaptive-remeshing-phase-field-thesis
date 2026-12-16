# Compilation warning inventory — in progress

Current PDF: 76 pages; SHA-256 D80FB377964F6029E20430AC27BB5E0294360B72EB3921801EE025DD5BB2176B.
Final LaTeX log: zero overfull hboxes, zero overfull vboxes, 105 underfull hbox messages, zero undefined references and zero undefined citations. Underfull messages have not all been reviewed individually. MiKTeX reports user/administrator updates out of sync and latexmk returns exit 1 despite reporting all targets up to date; clean build exit is outstanding. Physical-page text bounds checked by Poppler bbox extraction; clipping and intended margins are separate outstanding checks.

## 79-page same-file update

PDF SHA-256 `B4A03191655FF079C235D888967944A28768B92C1ECFA1737C18F0B936FC41C8`; zero overfull horizontal/vertical boxes, zero undefined references or citations, 88 underfull horizontal boxes. MiKTeX user/administrator updates remain out of sync: latexmk reports targets up to date but returns exit 1. The first attempt to use `\arraybackslash` failed because `array` was not loaded; the package was added and the subsequent build produced the PDF. Underfull diagnostics and complete final visual QA remain open.

## Second-pass build

The full rebuild completed with exit 0. No overfull boxes, undefined references, or undefined citations were found in the final log by text search. Underfull boxes persist, mainly in narrow table cells, and MiKTeX reports that user and administrator updates are out of sync. Visual review remains incomplete.
