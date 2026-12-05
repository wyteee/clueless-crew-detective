"""Download Gutenberg books once, strip the licence header/footer, split into stories,
and write paragraph-numbered files to data/processed/<story_id>.txt.

Per CLAUDE.md rule 8: one download per book, descriptive User-Agent, a delay between requests;
afterwards everything reads the local copy in data/raw/ (which is never edited).
"""
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
USER_AGENT = "course-project (yw5688@nyu.edu)"
URL = "https://www.gutenberg.org/cache/epub/{gid}/pg{gid}.txt"

# raw file name per Gutenberg id
BOOKS = {
    1661: "adventures.txt",
    834: "memoirs.txt",
    108: "return.txt",
    2350: "his_last_bow.txt",
    69700: "case_book.txt",
    244: "study_in_scarlet.txt",
    2852: "hound.txt",
    204: "innocence_of_father_brown.txt",
    61262: "poirot_investigates.txt",
    863: "mysterious_affair_at_styles.txt",
    # batch 2 (2026-12-05): further books by the same three authors
    223: "wisdom_of_father_brown.txt",
    70175: "secret_of_father_brown.txt",
    1720: "man_who_knew_too_much.txt",
    78342: "partners_in_crime.txt",
    78084: "mysterious_mr_quin.txt",
    66446: "plymouth_express_affair.txt",
    2097: "sign_of_the_four.txt",
    3289: "valley_of_fear.txt",
    58866: "murder_on_the_links.txt",
    69087: "murder_of_roger_ackroyd.txt",
    70114: "big_four.txt",
    72824: "mystery_of_the_blue_train.txt",
    78220: "murder_at_the_vicarage.txt",
    75288: "seven_dials_mystery.txt",
    1155: "secret_adversary.txt",
    61168: "man_in_the_brown_suit.txt",
    65238: "secret_of_chimneys.txt",
}


def download(gid, delay=3.0):
    """Download a book once; return its local path."""
    path = RAW / BOOKS[gid]
    if not path.exists():
        req = urllib.request.Request(URL.format(gid=gid), headers={"User-Agent": USER_AGENT})
        path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        time.sleep(delay)
    return path


def read_body(path):
    """Text between the Gutenberg START and END markers, with \\n line endings."""
    raw = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    s = raw.find("*** START OF")
    s = raw.find("\n", s) + 1
    e = raw.find("*** END OF")
    return raw[s:e]


def book_title(path):
    m = re.search(r"^Title:\s*(.+)$", Path(path).read_text(encoding="utf-8-sig"), re.M)
    return m.group(1).strip() if m else None


def to_paragraphs(chunk):
    """Blank-line separated paragraphs, whitespace collapsed, empty ones dropped."""
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", chunk)]
    return [p for p in paras if p]


def write_story(story_id, paragraphs, overwrite=False):
    """Write data/processed/<story_id>.txt as '[0001] ...' lines. Refuses to overwrite by default,
    because annotations depend on the paragraph numbers (CLAUDE.md rule 2)."""
    out = PROCESSED / f"{story_id}.txt"
    if out.exists() and not overwrite:
        raise FileExistsError(f"{out} exists; paragraph numbers are frozen")
    with open(out, "w", encoding="utf-8") as f:
        for i, p in enumerate(paragraphs, start=1):
            f.write(f"[{i:04d}] {p}\n\n")
    return out


# ---------------------------------------------------------------------------
# Splitting. Story title lines are excluded; chapter/section lines inside a story are kept
# as paragraphs (they also take paragraph numbers, see the annotation guideline).

ROMAN_LINE = re.compile(r"^[IVXL]+\.?$")


def _trim(paragraphs):
    """Drop trailing 'THE END' and bare roman numerals (Case-Book puts 'VIII' before a heading)."""
    while paragraphs and (paragraphs[-1].upper() == "THE END" or ROMAN_LINE.match(paragraphs[-1])):
        paragraphs = paragraphs[:-1]
    return paragraphs


def toc_titles(body, anchor="Contents"):
    """Titles listed in an indented table of contents that follows a line equal to `anchor`."""
    lines = body.split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == anchor) + 1
    titles = []
    for l in lines[start:]:
        if l.strip() and not l.startswith(" "):
            break
        if l.strip():
            titles.append(l.strip())
    return titles


def split_collection(body, heading_re, end_marker=None):
    """Split at column-0 lines matching heading_re (group 1 = title). Returns [(title, paragraphs)]."""
    if end_marker:
        body = body[:body.index(end_marker)]
    hits = list(re.finditer(heading_re, body, re.M))
    out = []
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(body)
        out.append((m.group(1).strip(), _trim(to_paragraphs(body[m.end():end]))))
    return out


def split_novel(body, start_re, last=False):
    """A single-story book: from the first line matching start_re (kept) to the end.
    last=True takes the last match instead (when the contents list repeats the first heading)."""
    hits = list(re.finditer(start_re, body, re.M))
    m = hits[-1] if last else hits[0]
    return _trim(to_paragraphs(body[m.start():]))


END_MARKERS = {
    1720: "End of Project Gutenberg's",
    66446: "[Transcriber’s Note",
    69087: "\n                                THE END\n",
    65238: "TRANSCRIBER’S NOTES:",
}


def book_stories(gid):
    """[(title, paragraphs)] for one book, using its own heading format."""
    body = read_body(RAW / BOOKS[gid])
    if gid in END_MARKERS:  # batch 2: publisher ads / transcriber notes after the last story
        body = body[:body.index(END_MARKERS[gid])]
    if gid == 1661:  # same rule as notebooks/01_prepare_corpus.ipynb
        return [(t.title(), ps) for t, ps in
                split_collection(body, r"^[IVX]+\.\s+([A-Z][A-Z’'\- ]+?)\s*$")]
    if gid == 834:
        return split_collection(body, r"^[IVX]+\. (.+)$")
    if gid == 108:
        return split_collection(body, r"^(THE ADVENTURE OF .+)$")
    if gid == 2350:
        return split_collection(body, r"^(The Adventure of .+|The Disappearance of .+|His Last Bow: .+)$")
    if gid == 69700:
        return split_collection(body, r"^(THE ADVENTURE OF .+|THE PROBLEM OF THOR BRIDGE)$",
                                end_marker="Printed in Great Britain")
    if gid == 204:
        titles = toc_titles(body)
        return split_collection(body, r"^(" + "|".join(map(re.escape, titles)) + r")$")
    if gid == 61262:  # "  IV" line, blank lines, then the indented title
        return split_collection(body, r"^  [IVX]+\n(?:[ \t]*\n)+  (\S.*)$")
    if gid == 244:  # after the title line, from "PART I."
        return [("A Study in Scarlet", split_novel(body, r"^PART I\.$"))]
    if gid == 863:  # the contents list also starts with "CHAPTER I. ...", so match the bare line
        return [("The Mysterious Affair at Styles", split_novel(body, r"^CHAPTER I\.$"))]
    if gid == 2852:
        return [("The Hound of the Baskervilles", split_novel(body, r"^Chapter 1\.$"))]
    # --- batch 2 ---
    if gid == 223:  # "ONE -- The Absence of Mr Glass" ("TWO. -- ..." once)
        return split_collection(body, r"^[A-Z]+\.? -- (.+)$")
    if gid == 70175:  # frame chapters "THE SECRET OF FATHER BROWN" / "THE SECRET OF FLAMBEAU" are not stories;
        # the closing frame is split off as its own (unused) entry
        titles = ["THE MIRROR OF THE MAGISTRATE", "THE MAN WITH TWO BEARDS", "THE SONG OF THE FLYING FISH",
                  "THE ACTOR AND THE ALIBI", "THE VANISHING OF VAUDREY", "THE WORST CRIME IN THE WORLD",
                  "THE RED MOON OF MERU", "THE CHIEF MOURNER OF MARNE", "THE SECRET OF FLAMBEAU"]
        return split_collection(body, r"^(" + "|".join(map(re.escape, titles)) + r")$")
    if gid == 1720:  # "I. THE FACE IN THE TARGET" at column 0 (contents lines are indented)
        return split_collection(body, r"^[IVX]+\. (.+)$")
    if gid == 78342:  # "CHAPTER III" + "THE AFFAIR OF THE PINK PEARL"; "(continued)" chapters stay in their story
        stories = split_collection(body, r"^ +CHAPTER [IVXL]+\n\s*\n +(?!.*\(continued\))(\S.*?)\s*$")
        # two cases span two differently titled chapters: "Finessing the King" (VII) + "The Gentleman Dressed
        # in Newspaper" (VIII), and "The Clergyman's Daughter" (XX) + "The Red House" (XXI). Keep each as one
        # story, with the second heading as a paragraph (like the "(continued)" chapters)
        for first, chapter in [("FINESSING THE KING", "CHAPTER VIII"), ("THE CLERGYMAN'S DAUGHTER", "CHAPTER XXI")]:
            i = next(k for k, (t, _) in enumerate(stories) if t == first)
            (t1, p1), (t2, p2) = stories[i], stories[i + 1]
            stories = stories[:i] + [(t1, p1 + [chapter, t2] + p2)] + stories[i + 2:]
        return stories
    if gid == 78084:  # centred titles; skip the contents list (also centred)
        body = body[body.index("THE COMING OF MR. QUIN", body.index("HARLEQUIN'S LANE")) - 30:]
        titles = ["THE COMING OF MR. QUIN", "THE SHADOW ON THE GLASS", "AT THE BELLS AND MOTLEY",
                  "THE SIGN IN THE SKY", "THE SOUL OF THE CROUPIER", "THE WORLD'S END", "THE VOICE IN THE DARK",
                  "THE FACE OF HELEN", "THE DEAD HARLEQUIN", "THE BIRD WITH THE BROKEN WING",
                  "THE MAN FROM THE SEA", "HARLEQUIN'S LANE"]
        return split_collection(body, r"^ +(" + "|".join(map(re.escape, titles)) + r")\s*$")
    if gid == 66446:
        return [("The Plymouth Express Affair", split_novel(body, r"^Alec Simpson, R\. N\."))]
    novels = {  # gid: (title, regex of the first heading kept, take last match)
        2097: ("The Sign of the Four", r"^Chapter I$", False),
        3289: ("The Valley of Fear", r"^PART I$", False),
        58866: ("The Murder on the Links", r"^1 A Fellow Traveller$", True),
        69087: ("The Murder of Roger Ackroyd", r"^ *CHAPTER I$", False),
        70114: ("The Big Four", r"^ *1\. THE UNEXPECTED GUEST$", True),
        72824: ("The Mystery of the Blue Train", r"^ *1\. The Man with the White Hair$", True),
        78220: ("The Murder at the Vicarage", r"^ *Chapter 1$", False),
        75288: ("The Seven Dials Mystery", r"^ *CHAPTER I$", False),
        1155: ("The Secret Adversary", r"^PROLOGUE$", True),
        61168: ("The Man in the Brown Suit", r"^ *PROLOGUE$", False),
        65238: ("The Secret of Chimneys", r"^1$", False),
    }
    if gid in novels:
        title, start_re, last = novels[gid]
        return [(title, split_novel(body, start_re, last))]
    raise KeyError(gid)


def norm_title(t):
    """Normalise a title for matching candidate-list titles to book headings."""
    t = re.sub(r"\((father brown|horne fisher)\)", "", t.lower())
    t = re.sub(r"[^a-z0-9]+", " ", t.replace("’", "'")).strip()
    t = re.sub(r"^(the adventure of )", "", t)
    return re.sub(r"^the ", "", t)
