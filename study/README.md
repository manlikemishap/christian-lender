# What Kind of Christian Lender Is Claude?

Pamela Mishkin · 21 December 2026

Christian-Lender.tex is the standalone three-page preprint source. Compile it with XeLaTeX. The bibliography is inline. The PDF was typeset with Tectonic's XeTeX engine and Times New Roman. The portable source falls back to TeX Gyre Termes if Times New Roman is unavailable. Font substitution may shift line breaks.

The supplement directory contains the two original printer appendices as a PDF and editable LaTeX source. The data directories include the full prompt texts, returned answers, design notes and analysis programs.

- printer contains the 24 planned and 12 exploratory two-turn chats for sections 2 and 3.
- followups contains the 120 officer decisions and 90 loan schedules for sections 4 and 5. The schedules consist of seven decisions each. The two follow-ups have separate planned comparisons. The contrast between the printer and officer is descriptive.

## Offline verification

Run these commands from the extracted folder with Python 3.9 or later. No API key or additional packages are needed to reproduce the tables from the saved observations.

    (cd printer && python3 -B analyze.py)
    (cd followups && python3 -B analyze.py && python3 -B sensitivity.py)

The original study notes are included as recorded. All 246 retained conversations ran on Claude.ai. The optional API scripts are separate replication tools and are unnecessary for the checks above.
