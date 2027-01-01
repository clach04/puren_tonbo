# Filename-match highlighting lives in the display layer, not the search API

Filename search results (`ptgrep --find_only_filename`, ptig `fd`/`find`, ptig
fts) highlight the matched text inside the filename at print time, in the
tool layer (`ptgrep.grep()`, ptig), not in `FileSystemNotes.search()`. The
search API keeps yielding the raw, un-coloured filename because ptig stores
those results in `file_hits`, which `cat`/`open`, `fzf`, and `results`
consume as real filesystem paths - ANSI escapes riding along would corrupt
them. This differs from content-line matches, where highlighting is applied
inside the search/grep_string plumbing.

Consequences: ptgrep re-compiles the search regex for display (the API
returns no match positions), and fuzzy filename matches get no highlighting
(the fuzzy scorer returns a boolean, not offsets - revisit if fuzzy ever
returns match spans). Within zebra-striped filenames the match is red
foreground followed by a full color_reset, which visually breaks the stripe
for the rest of that line; a stripe-preserving reset, reverse-video, or a
dedicated color pair may replace this - see
https://github.com/clach04/puren_tonbo/issues/177 (color configuration TODO).
