# Decisions log

Choices made without stopping to ask, per the build brief. Newest at the bottom of each section.

## Workspace

* **D-01 ResumeDOG location.** The brief expects `./resumedog`; the project lives at
  `C:\Users\Gaura\Downloads\ResumeDOG-main (1)\ResumeDOG-main`. It is read in place (read only) and was not
  copied or moved. The brief's "./resumedog" refers to that path throughout these docs.
* **D-02 Repo.** `career-setu/` is its own git repository. The Desktop-level repo above it is not used.
* **D-03 Spec.** `docs/CAREER_SETU.md` is the text of "Career Setu Technical & Implementation Document" (PDF,
  31 Oct 2026). Where the PDF extraction mangled Assamese conjuncts, the build prompt's spelling is used.

## Porting

* **D-04 Parser licence.** ResumeDOG's PDF reader uses PyMuPDF (AGPL-3.0) and its DOCX path needs LibreOffice;
  the parser module itself is vendored from a third-party repository. Career Setu re-implements the parser on
  pdfplumber (MIT) + python-docx (MIT), porting only the generic cleaning rules and ideas. See PORTING_LOG.md.
* **D-05 No scoring to port.** ResumeDOG has no ATS/scoring logic; `ScoringEngine` is new code.
