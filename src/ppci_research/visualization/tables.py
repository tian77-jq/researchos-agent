import csv
from pathlib import Path


def _latex(value):
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in str(value))


def export_table(rows, stem):
    if not rows:
        raise ValueError("Cannot export an empty table")
    keys = list(rows[0])
    if any(set(row) != set(keys) for row in rows):
        raise ValueError("Table columns differ")
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    with stem.with_suffix(".csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)

    def markdown(value):
        return str(value).replace("|", "\\|").replace("\n", "<br>")

    lines = [
        "| " + " | ".join(markdown(k) for k in keys) + " |",
        "| " + " | ".join("---" for _ in keys) + " |",
    ]
    lines += ["| " + " | ".join(markdown(row[k]) for k in keys) + " |" for row in rows]
    stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    latex = [
        r"\begin{tabular}{" + "l" * len(keys) + "}",
        " & ".join(_latex(k) for k in keys) + r" \\",
        r"\hline",
    ]
    latex += [" & ".join(_latex(row[k]) for k in keys) + r" \\" for row in rows]
    latex += [r"\end{tabular}"]
    stem.with_suffix(".tex").write_text("\n".join(latex) + "\n", encoding="utf-8")
    return [stem.with_suffix(ext) for ext in (".csv", ".md", ".tex")]
