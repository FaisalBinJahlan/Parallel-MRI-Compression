# Sources and publication details

The sequential implementation comes from [srt8-k/Parallel-Computer-project](https://github.com/srt8-k/Parallel-Computer-project/tree/18043870b751c5d11b65ddc1308f183cc3348fc6),
revision `18043870b751c5d11b65ddc1308f183cc3348fc6`. The four compressor modules
are preserved byte for byte. The sequential guide is adapted to this repository's folder layout and member labels.

The parallel runner is the reference Stage 3 implementation. Algorithm and timing
logic are unchanged. Both sequential dependency copies replace personal-name prompts and examples
with member-label prompts such as `Member 01`; the public dependency hash
has been updated to match those text-only edits. The Stage 1 workbook uses member
numbers and leaves academic ID cells blank.

Published data replace personal member labels consistently with Member 01 through
Member 10. Hardware specifications and measured numeric values are retained.
Private archive filenames, academic IDs, local system paths, and the mapping back
to personal names are not included. The original report and evidence archive are
kept separately from this public repository.

These public data support the benchmark comparisons documented in the README.
The source snapshot does not reproduce the upstream Git history. No new license
is asserted over the upstream code or dataset.
