"""Generate paired Thai/English challenges. Only the fixed prompt is sent to a model."""

import json
from itertools import combinations, permutations
from pathlib import Path


def build() -> dict:
    cases = []

    def pair(
        category: str, en: str, th: str, answer: int | str | dict, data: str = ""
    ) -> None:
        structured = isinstance(answer, dict)
        for lang, q in (("en", en), ("th", th)):
            suffix = {
                "en": "Return only the final answer, no explanation or formatting.",
                "th": "ตอบเฉพาะคำตอบสุดท้าย ไม่ต้องอธิบายหรือจัดรูปแบบ ใช้เลขอารบิกถ้ามีตัวเลข",
            }[lang]
            cases.append(
                dict(
                    category=category,
                    language=lang,
                    prompt=f"{q}\n{data}\n{suffix}".replace("\n\n", "\n"),
                    metric="schema" if structured else "exact",
                    expected=json.dumps({"const": answer}, separators=(",", ":"))
                    if structured
                    else str(answer),
                )
            )

    for i in range(5):
        weights = [4 + i, 2 + i, 9 + i, 1 + i, 3, 4, 6 - i, 1, 7, 3 + i]
        edges = dict(
            zip(
                ["AB", "AC", "AD", "CB", "BD", "BE", "CD", "DE", "DF", "EF"],
                weights,
                strict=True,
            )
        )
        routes = [
            "A" + "".join(p) + "F" for n in range(1, 5) for p in permutations("BCDE", n)
        ]
        costs = [
            sum(edges[r[j : j + 2]] for j in range(len(r) - 1))
            for r in routes
            if all(r[j : j + 2] in edges for j in range(len(r) - 1))
        ]
        pair(
            "Routing",
            "Directed graph. AB:4 would mean A to B costs 4. What is the minimum total cost from A to F?",
            "กราฟมีทิศทาง เช่น AB:4 หมายถึง A ไป B มีค่าใช้จ่าย 4 จาก A ไป F มีค่าใช้จ่ายรวมน้อยที่สุดเท่าไร",
            min(costs),
            " ".join(f"{k}:{v}" for k, v in edges.items()),
        )

        jobs = [
            (0, 4, 8 + i),
            (1, 3, 6),
            (3, 6, 7 + i),
            (4, 8, 13),
            (6, 9, 9),
            (8, 10, 5 + i),
            (9, 11, 6),
        ]
        sets = [s for n in range(len(jobs) + 1) for s in combinations(jobs, n)]
        best = max(
            sum(j[2] for j in s)
            for s in sets
            if all(a[1] <= b[0] for a, b in zip(s, s[1:]))
        )
        pair(
            "Scheduling",
            "Jobs are (start,end,reward). One worker. End and start can coincide. What is the maximum reward from non-overlapping whole jobs?",
            "งานแต่ละชิ้นระบุ (เริ่ม,จบ,รางวัล) คนเดียวรับงานเต็มชิ้นที่เวลาไม่ทับกันได้ เวลาเริ่มตรงเวลาจบอีกงานได้ รางวัลรวมสูงสุดเท่าไร",
            best,
            str(jobs),
        )

        cap = 13 + i
        items = [(3, 6), (5, 10), (4, 9), (2, 3), (7, 15), (6, 11)]
        scores = [
            sum(v for _, v in s)
            for s in combinations(items, 3)
            if sum(w for w, _ in s) <= cap
        ]
        pair(
            "Packing",
            f"Choose exactly three distinct items (weight,value). Total weight must not exceed {cap}. Find the maximum total value.",
            f"เลือกของต่างกัน 3 ชิ้นพอดี แต่ละคู่คือ (น้ำหนัก,มูลค่า) น้ำหนักรวมไม่เกิน {cap} มูลค่ารวมสูงสุดเท่าไร",
            max(scores),
            str(items),
        )

        seq = [13, 7 + i, 2, 19, 8 - i, 11, 3 + i]
        code = [
            "a = [[0]] * 3\na[0].append(4)\na[1] = [7]\nprint(sum(map(sum,a)))",
            "x = [1,2,3,4]\ny = x[1:]\nx[2] = 10\ny.append(x.pop())\nprint(sum(x)-sum(y))",
            "f = [lambda x: x+i for i in range(4)]\nprint(sum(g(2) for g in f))",
            "def f(x, a=[]):\n    a.append(x)\n    return sum(a)\nprint(f(2)+f(3)+f(1,[])+f(4))",
            "it = iter(range(1,9))\nprint(sum(a*b for a,b in zip(it,it)))",
        ][i]
        pair(
            "Python",
            "Trace Python 3.12 without executing. What integer is printed?",
            "ไล่โค้ด Python 3.12 โดยไม่รัน พิมพ์จำนวนเต็มใดออกมา",
            [15, 0, 20, 17, 100][i],
            code,
        )

        # Intersect half-open ranges by counting integer time slots.
        ranges = [(1, 7), (3 + i, 10 + i), (6, 9), (8, 14), (12, 14 + i), (14, 21)]
        overlap = sum(sum(a <= t < b for a, b in ranges) >= 2 for t in range(22))
        pair(
            "Overlap",
            "Each session covers [start,end) in minutes. For how many minutes in total are at least two sessions active? Count each minute once.",
            "แต่ละช่วงเริ่มที่นาทีแรกและไม่รวมนาทีจบ รวมแล้วมีกี่นาทีที่มีอย่างน้อยสองช่วงทำงานพร้อมกัน นับแต่ละนาทีครั้งเดียว",
            overlap,
            str(ranges),
        )

        events = [
            ("A", 1, 10),
            ("B", 3, 7 + i),
            ("A", 4, 8 + i),
            ("C", 1, 20),
            ("B", 2, 15),
            ("D", 1, 0 if i % 2 else 3 + i),
            ("C", 5, 0),
            ("A", 2, 14),
        ]
        latest = {k: v for k, _, v in sorted(events, key=lambda t: t[1])}
        pair(
            "Reconciliation",
            "Records are (id,version,balance), out of order. Keep only the highest version per id, including zero. Return a JSON object with keys sum (total balance) and positive (number of ids with balance > 0).",
            "ข้อมูล (รหัส,เวอร์ชัน,ยอด) ไม่เรียงลำดับ เก็บเฉพาะเวอร์ชันสูงสุดต่อรหัสแม้ยอดเป็นศูนย์ ตอบ JSON มีคีย์ sum (ยอดรวม) กับ positive (จำนวนรหัสที่ยอดมากกว่าศูนย์)",
            dict(
                sum=sum(latest.values()), positive=sum(v > 0 for v in latest.values())
            ),
            json.dumps(events),
        )

        # Earliest finish time is the longest prerequisite chain.
        a, b, c, d, e, f = 2 + i, 6, 4, 3 + 2 * i, 7, 2
        finish = max(max(a, b) + d, a + c + e) + f
        pair(
            "Dependencies",
            "Tasks run in parallel when possible from time 0. Each entry is task:duration:prerequisites. A task needs ALL prerequisites finished. Earliest finish time of F?",
            "งานเริ่มได้ตั้งแต่เวลา 0 ทำพร้อมกันได้ แต่ต้องรอทุกงานที่ระบุเสร็จก่อน รูปแบบ งาน:ระยะเวลา:งานที่ต้องรอ งาน F เสร็จเร็วที่สุดเวลาใด",
            finish,
            f"A:{a}:- B:{b}:- C:{c}:A D:{d}:AB E:{e}:C F:{f}:DE",
        )

        k = 3 + i
        # Smooth a sequence before applying a threshold. Avoid rounding.
        windows = [sum(seq[j : j + 3]) for j in range(len(seq) - 2)]
        pair(
            "Windows",
            f"Take all consecutive length-3 windows, stride 1. Count those with mean strictly greater than {k + 4}. Return JSON with keys count and maxSum (largest sum among ALL windows).",
            f"เลื่อนหน้าต่างขนาด 3 ทีละหนึ่งช่อง นับหน้าต่างที่ค่าเฉลี่ยมากกว่า {k + 4} อย่างเคร่งครัด ตอบ JSON คีย์ count และ maxSum (ผลรวมสูงสุดจากทุกหน้าต่าง)",
            dict(count=sum(x > 3 * (k + 4) for x in windows), maxSum=max(windows)),
            str(seq),
        )

        # Open world: an absent proof in either direction is unknown.
        facts = [
            ("A -> B, B -> C, C -> !D, A", "D", "NO"),
            ("A -> B, B -> C, D -> C, A", "D", "UNKNOWN"),
            ("A -> B, B & C -> D, A, C", "D", "YES"),
            ("B -> !C, D -> B, A -> D, A", "C", "NO"),
            ("A & B -> C, C -> D, A, E -> B", "D", "UNKNOWN"),
        ][i]
        pair(
            "Entailment",
            f"Use only forward chaining. ! is negation, & means AND. Is {facts[1]} proved? YES if proved, NO if its negation is proved, UNKNOWN otherwise.",
            f"อนุมานตามลูกศรไปข้างหน้าเท่านั้น ! คือปฏิเสธ & คือและ ถ้าพิสูจน์ {facts[1]} ได้ตอบ YES ถ้าพิสูจน์คำปฏิเสธได้ตอบ NO นอกนั้นตอบ UNKNOWN",
            facts[2],
            facts[0],
        )

        n = 20 + 3 * i
        paths = [0] * (n + 1)
        paths[0] = 1
        blocked = {4 + i, 11, 17 + i}
        for j in range(1, n + 1):
            if j not in blocked:
                paths[j] = sum(paths[j - step] for step in (1, 2) if j >= step)
        pair(
            "Counting",
            f"Start on step 0. Move up 1 or 2 each time. Never land on a forbidden step. How many distinct sequences reach exactly step {n}? Forbidden steps:",
            f"เริ่มที่ขั้น 0 ขึ้นครั้งละ 1 หรือ 2 ขั้น ห้ามเหยียบขั้นต้องห้าม มีลำดับการก้าวต่างกันกี่แบบที่จบตรงขั้น {n} ขั้นต้องห้ามคือ",
            paths[n],
            str(sorted(blocked)),
        )
    return {"name": "Hard 100 · Paired Thai and English", "cases": cases}


if __name__ == "__main__":
    Path("hard100.json").write_text(
        json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
