def normalize_list(csv_text: str):
    if not csv_text:
        return []
    return [x.strip().lower() for x in csv_text.split(",") if x.strip()]


def match_score(student_skills_csv: str, required_skills_csv: str):
    s = set(normalize_list(student_skills_csv))
    r = set(normalize_list(required_skills_csv))
    if not r:
        return 0, []
    common = sorted(list(s.intersection(r)))
    score = int(round((len(common) / len(r)) * 100))
    return score, common
