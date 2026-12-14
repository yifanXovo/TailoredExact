# Round175 complete public evidence

Use this entry point for the scientific core **and** the 28 compact progress files. It supersedes the core-only recovery command in the [evidence guide](../README.md). The measured C++, commitments, proof sources, algorithm choices, comparisons and [report](../final_report.md) are unchanged.

## Recover from one fixed commit

Use CPython 3.12 with assertions, HTTPS and a full Git history of the delivered branch. From the repository root, choose a new empty destination. The program selects the first commit adding the [selective recovery correction](recovery_fix.json). The separate delivery receipt and the Draft PR identify that commit by its full SHA. Use `--commit <40-hex-SHA>` to supply it explicitly.

```powershell
python -B scripts/round175_release.py all --empty E:\codes\ExactEBRP-work\restore\round175-reader-complete
```

The [reader](../../../scripts/round175_release.py) checks the Git tree against the unchanged [core commit](https://github.com/yifanXovo/TailoredExact/commit/0354fb59153f7ab860cd2b2d31baf466b6368683). It permits only the recovery entry, this directory and separate delivery records to be added. It retrieves all public payloads directly by Git identity into the new root, with no local producer fallback. Use `--resume` with the same directory for interrupted transfers. The individual steps are `fetch` and `review`. The second runs the newly downloaded code. Both default and full checks require zero Optimize calls.

Every payload and alias is checked by SHA-256 and length. By default the verifier materializes the run bindings for all 196 positions and the production root LP vectors and the raw evidence needed for the K B/S/P/E block, XC LP diagnostics, PB C/N/A, every V comparison and all 28 compact progress files. The remaining raw members are verified while streaming. The initial selective read missed a cross-stage vector needed for XC. It was present in the public archive and fully expanded core. This version includes that dependency. To write every raw member, add `--full` to the command, allowing for 10.35 GB of file contents plus filesystem allocation and source materials. See `release_recovery.json` for the end-to-end counts, download record and offline checks. The source archive supports 11 measured configurations. See the [guide](../README.md) for rebuilds, provenance and launching a separate paid reproduction.

## Scope and clock

The [first public recovery](../delivery/public_recovery.json) fully expanded 1,010,268 original files (10,329,405,406 bytes) across 81 packs and replayed the audits. It covered the logs and journals used to determine qualification, timing and outcomes. During the bounded workspace inspection we also found 28 read-only progress CSVs written by the inherited compact executable into `results/gurobi_work` inside this round's checkout. The [supplement](progress.tar.xz) adds all 25 P and three PS files to the original evidence. It preserves 17,712,873 more bytes. The complete set has **1,010,296 logical members and 10,347,118,279 bytes** in 82 packs. The two components are disjoint.

The manifest maps original paths and compact result hashes to `auxiliary/<version>/<run>/gurobi.progress.csv` under the restore root. A MIP sample uses elapsed time since callback-state construction. An appended `solver_final` row, when present, uses Native Runtime. The last sample need not equal the final bound or the production clock. The journal, physical evidence and qualified return still govern all proof and checkpoint comparisons. The [independent check](check.py) and [supplement review](review.md) cover these distinctions. Run `python -B results/unified_exact_round175/compact_progress/check.py` from the repository or retrieved root.
