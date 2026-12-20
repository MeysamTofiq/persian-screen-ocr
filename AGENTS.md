# Persian Screen OCR — project instructions

- This is a local community development of NormCap by dynobo, based on https://github.com/dynobo/normcap. Keep its history, copyright, LICENSE and attribution. The license is GPL-3.0-or-later.
- The user explicitly requires local development and review first. Do not create a public repository, upload files, push commits, publish releases or submit pull requests until the user explicitly authorizes publication for this project. Any eventual publication must credit NormCap and its author and distinguish our modifications from the upstream project.
- The active project directory is `E:\Pyton\Persian-Screen-OCR`. The earlier `E:\Pyton\normcap-persian` is preserved; do new project work here.
- Read `PROJECT_CONTEXT.local.md` for the handoff, reproduction details, local tools and current limitations.
- `.private-samples/` contains the user's local screenshots and commercial data. It is excluded by Git. Do not publish it, attach it to upstream reports, or send it to external OCR/AI services without explicit user permission. Prefer synthetic data in committed regression fixtures.
- The requested workflow is screen region capture -> editable Persian/English OCR -> Google search, Word DOCX and tabular Excel XLSX. Preserve Persian text direction, Latin product codes and numeric cell types without changing identifiers.
- Test actual OCR separately from parsing and file export. Passing export tests does not prove OCR accuracy. Never report the table workflow as complete while the user's reproduction remains garbled or columns are missing.
- Keep development local and communicate in Persian. The user will decide when the finished project should be published.
