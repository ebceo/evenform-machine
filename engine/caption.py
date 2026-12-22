"""Caption rules. Used as a hard check on generated captions, and as a warning on the user's own edits."""
import re

CTA = "Comment RESET for the free 7-Day Reset Guide"
BANNED = ["best", "proven", "guarantee", "guaranteed", "miracle", "secret", "cure", "cures", "detox",
          "100%", "scientifically", "science says", "studies show", "doctors hate", "instantly", "overnight"]


def problems(text):
    out = []
    low = text.lower()
    for word in BANNED:
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", low):
            out.append(f'uses "{word}"')
    if "save this" not in low:
        out.append('no "save this"')
    if "?" not in text:
        out.append("no question")
    if CTA.lower() not in low:
        out.append(f'missing the CTA "{CTA}"')
    tags = re.findall(r"#\w+", text)
    if len(tags) != 5:
        out.append(f"{len(tags)} hashtags instead of 5")
    first = text.strip().split("\n")[0]
    if not first or first.startswith("#") or len(first) > 125:
        out.append("the first line must be a hook of at most 125 characters")
    if len(text) > 2200:
        out.append("longer than Instagram's 2,200 characters")
    return out
