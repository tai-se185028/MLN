"""Extract ITE302c markdown exam files into questions-ite302c.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "questions-ite302c.json"
REPORT = ROOT / "extraction-report-ite302c.md"

SOURCES = [
    ("De_ITE302c_FESP24.md", "SP24 - FE"),
    ("De_ITE302c_RESP24.md", "SP24 - RE"),
    ("De_ITE302c_SU24_FE.md", "SU24 - FE"),
    ("De_ITE302c_SU24_RE.md", "SU24 - RE"),
    ("De_ITE302c_FA24_FE.md", "FA24 - FE"),
    ("De_ITE302c_FA24_RE.md", "FA24 - RE"),
    ("De_ITE302c_SP25_FE.md", "SP25 - FE"),
    ("De_ITE302c_SP25_RE.md", "SP25 - RE"),
    ("De_ITE302c_SU25_FE.md", "SU25 - FE"),
    ("De_ITE302c_SU25_RE.md", "SU25 - RE"),
    ("De_ITE302c_SP26_FE.md", "SP26 - FE"),
    ("De_ITE302c_SU26_FE.md", "SU26 - FE"),
    ("De_ITE302c_SU26_RE.md", "SU26 - RE"),
]

HEADING_RE = re.compile(r"^###\s*\**\s*Câu\s+(\d+)", re.IGNORECASE)
QUESTION_RE = re.compile(r"^\*\*Câu hỏi:?\*\*\s*:?\s*(.*)$", re.IGNORECASE)
OPTIONS_HEADER_RE = re.compile(r"^\*\*Danh sách đáp án:?\*\*\s*$", re.IGNORECASE)
OPTION_RE = re.compile(r"^\s*[-*]\s+([A-H])[.)]\s*(.*)$")
ANSWER_RE = re.compile(r"^\*\*Đáp án đúng:?\*\*\s*:?\s*(.*)$", re.IGNORECASE)
TOPIC_RE = re.compile(r"^\*\*Thuộc kiến thức:?\*\*\s*:?\s*(.*)$", re.IGNORECASE)
EXPLAIN_RE = re.compile(r"^\*\*Giải thích:?\*\*\s*:?\s*(.*)$", re.IGNORECASE)


def clean(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*([^*\n]+?)\*", r"\1", text)
    return text.strip()


def extract_answer_indexes(answer_raw: str, option_count: int) -> list[int]:
    letters = re.findall(r"\*\*([A-H])\.", answer_raw)
    if not letters:
        letters = re.findall(r"(?:^|[\s,*/&])([A-H])\.", clean(answer_raw))
    return sorted({ord(letter) - 65 for letter in letters if ord(letter) - 65 < option_count})


def parse_file(path: Path):
    blocks, current = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = HEADING_RE.match(line.strip())
        if m:
            current = {"num": int(m.group(1)), "lines": []}
            blocks.append(current)
        elif current is not None:
            current["lines"].append(line)

    questions, issues = [], []
    for block in blocks:
        q_text, options, answer_raw, answer_notes, explanation, topic = [], [], "", [], [], ""
        section = None
        for raw in block["lines"]:
            line = raw.rstrip()
            s = line.strip()
            if not s or s == "---":
                continue
            if (m := QUESTION_RE.match(s)) and section is None:
                section = "q"
                if m.group(1).strip():
                    q_text.append(m.group(1).strip())
                continue
            if OPTIONS_HEADER_RE.match(s):
                section = "opt"
                continue
            if (m := OPTION_RE.match(line)) and section in ("q", "opt"):
                section = "opt"
                options.append(clean(m.group(2)))
                continue
            if m := ANSWER_RE.match(s):
                section = "ans"
                answer_raw = m.group(1)
                continue
            if m := TOPIC_RE.match(s):
                section = "topic"
                topic = clean(m.group(1))
                continue
            if m := EXPLAIN_RE.match(s):
                section = "exp"
                if m.group(1).strip():
                    explanation.append(m.group(1).strip())
                continue

            if section == "q":
                q_text.append(s)
            elif section == "opt" and options:
                options[-1] += " " + clean(s)
            elif section == "ans":
                answer_notes.append(s)
            elif section == "exp":
                explanation.append(s)

        indexes = extract_answer_indexes(answer_raw, len(options))
        if not q_text:
            issues.append(f"Câu {block['num']}: không có nội dung câu hỏi")
        if not options:
            issues.append(f"Câu {block['num']}: không có lựa chọn")
        if not indexes:
            issues.append(f"Câu {block['num']}: không nhận diện được đáp án ({answer_raw!r})")

        exp_parts = []
        if explanation:
            exp_parts.append(clean(" ".join(explanation)))
        if answer_notes:
            exp_parts.append(clean(" ".join(answer_notes)))
        if topic:
            exp_parts.append(f"Kiến thức: {topic}")
        exp_text = "\n".join(exp_parts)

        questions.append({
            "sourceNumber": block["num"],
            "question": clean("\n".join(q_text)),
            "options": options,
            "correctAnswer": indexes[0] if len(indexes) == 1 else None,
            "correctAnswers": indexes if len(indexes) > 1 else None,
            "explanation": exp_text or None,
            "needsReview": not indexes,
        })
    return questions, issues


def main():
    exams, report, next_id = [], ["# Báo cáo trích xuất ITE302c", ""], 1
    for exam_id, (file_name, title) in enumerate(SOURCES, start=1):
        questions, issues = parse_file(ROOT / file_name)
        for q in questions:
            q["id"] = next_id
            next_id += 1
        ordered = [{"id": q.pop("id"), **q} for q in questions]
        for q in ordered:
            q.pop("sourceNumber", None)
        exams.append({"id": exam_id, "title": title, "questions": ordered})
        multi = sum(1 for q in ordered if q["correctAnswers"])
        report.append(
            f"- `{file_name}` → Đề {exam_id} ({title}): **{len(ordered)}** câu, nhiều đáp án: {multi}, lỗi: {len(issues)}"
        )
        report.extend(f"  - {i}" for i in issues)

    data = {"course": {"id": "ite302c", "title": "ITE302c"}, "exams": exams}
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    unique_sigs = {
        (" ".join(q["question"].casefold().split()), tuple(" ".join(o.casefold().split()) for o in q["options"]))
        for e in exams
        for q in e["questions"]
    }
    report.append("")
    report.append(
        f"Tổng: **{next_id - 1}** câu trong **{len(exams)}** đề (**{len(unique_sigs)}** câu không trùng cho Luyện tập tổng hợp)."
    )
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
