from collections import defaultdict


def choose(lines, topics):
    groups = defaultdict(list)
    for line in lines:
        if line.topic in topics:
            groups[line.topic].append(line)
    settled, conflicted = {}, set()
    for topic, records in groups.items():
        latest = max(line.effective for line in records)
        current = [line for line in records if line.effective == latest]
        if len({line.text for line in current}) > 1:
            conflicted.add(topic)
        else:
            settled[topic] = sorted(current, key=lambda line: line.id)[0]
    return settled, conflicted


def draft(facts):
    return [{"line": row.id, "claim": row.text} for row in facts.values()]


def checked(rows, facts):
    if not isinstance(rows, list):
        return []
    allowed = {row.id: row.text for row in facts.values()}
    if any(not isinstance(row, dict) or allowed.get(row.get("line")) != row.get("claim")
           or row.get("line") not in allowed for row in rows):
        return []
    if len({row["line"] for row in rows}) != len(allowed):
        return []
    return rows
