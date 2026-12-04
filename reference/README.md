# Reference baseline (read-only)

Byte-for-byte copies of the research files the baseline tests need, downloaded 2026-12-04 from the project's
research knowledge base and verified by size and SHA-256 (see `SHA256SUMS`, 13 files). Folder names mirror
the original layout. **Do not edit these files**; `tests/test_baseline_reference.py` fails if any byte changes.

* v0.2 baseline: `engine_v0.2.py`, rule pack, schema, `resources.json`, `resource.schema.json`, terminology,
  919 fixtures and the recorded report (946/946 checks).
* v0.1 history: `prototype.py`, rule pack, schema, 31 fixtures and the recorded report (36/36), kept for the
  legacy raw-bytes fingerprint convention.

**One deliberate change:** in `01_Source_Books/resources.json` the two `drive_file_id` values (private Google Drive
file IDs) are replaced by `REDACTED-PRIVATE-DRIVE-ID`; nothing else differs. The original file
(SHA-256 `22f32d4f6c1a656d7fae80fd4e525cc4315e3c7817d53b79f1604d664c75d156`) is kept privately and is not
published. The field is not used in any calculation, so the original engine still passes 946/946.

Not included: the source books (PDF), full extracted book texts, and other research documents.
The original engine and prototype are run unchanged by the test suite from a temporary flat copy.
