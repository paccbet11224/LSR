"""Deterministic task data and independent scoring; responses come from the real model."""

import ast
import json
import random

RULES = """Process events in given order. An event_id is consumed by its first occurrence, even
if that first event is invalid; ignore later occurrences and flag duplicate:<event_id>.
SALE counts only if status is settled and qty and unit_cents are positive integers.
For other SALE status flag inactive:<event_id>; for nonpositive qty/price flag invalid:<event_id>.
REFUND must have positive qty and refer to a previously accepted sale: otherwise flag
invalid:<event_id> or unknown_sale:<event_id> respectively. Reject an entire refund if its
qty exceeds that sale's remaining units and flag excess_refund:<event_id>.
Accepted refunds subtract qty * original unit_cents. net_units is accepted sale units minus
accepted refunds; accepted_sales is the number of accepted SALE events before refunds.
Return flags as a sorted unique list. Use exact integer arithmetic; a calculator tool is available.
Each case result has case_id, net_cents, net_units, accepted_sales, flags."""

SCENARIOS = ["direct", "autonomous_audit", "parallel_sessions", "dependency_chain", "recovery"]


def audit(events, case_id):
    seen, sales, flags = set(), {}, set()
    net = units = accepted = 0
    for row in events:
        eid = row["event_id"]
        if eid in seen:
            flags.add("duplicate:" + eid)
            continue
        seen.add(eid)
        qty = row["qty"]
        if row["kind"] == "SALE":
            if row["status"] != "settled":
                flags.add("inactive:" + eid)
            elif qty <= 0 or row["unit_cents"] <= 0:
                flags.add("invalid:" + eid)
            else:
                sales[eid] = [qty, row["unit_cents"]]
                accepted += 1
                units += qty
                net += qty * row["unit_cents"]
        elif qty <= 0:
            flags.add("invalid:" + eid)
        elif row["sale_id"] not in sales:
            flags.add("unknown_sale:" + eid)
        elif qty > sales[row["sale_id"]][0]:
            flags.add("excess_refund:" + eid)
        else:
            sales[row["sale_id"]][0] -= qty
            net -= qty * sales[row["sale_id"]][1]
            units -= qty
    return dict(
        case_id=case_id,
        net_cents=net,
        net_units=units,
        accepted_sales=accepted,
        flags=sorted(flags),
    )


def fixture(seed):
    rng = random.Random(seed)
    data = {}
    for case in ["north", "central", "south"]:
        rows = [
            dict(
                event_id=f"{case}-S{i}",
                kind="SALE",
                status="settled" if i not in {3, 8} else "pending",
                qty=rng.randint(2, 7),
                unit_cents=rng.randint(125, 1999),
            )
            for i in range(6)
        ]
        rows += [
            dict(rows[1]),
            dict(event_id=f"{case}-BAD", kind="SALE", status="settled", qty=-1, unit_cents=500),
        ]
        rows += [
            dict(event_id=f"{case}-R0", kind="REFUND", sale_id=f"{case}-S0", qty=1),
            dict(event_id=f"{case}-R1", kind="REFUND", sale_id=f"{case}-S0", qty=99),
            dict(event_id=f"{case}-R2", kind="REFUND", sale_id=f"{case}-S3", qty=1),
            dict(event_id=f"{case}-R3", kind="REFUND", sale_id=f"{case}-S2", qty=2),
        ]
        rows.append(dict(rows[-1]))
        data[case] = {"case_id": case, "rules": RULES, "events": rows}
    data["allocation_policy"] = {
        "instructions": "Use the upstream audit net_cents. reserve_cents=ceil(net_cents*7/100); available=net_cents-reserve_cents; ops_cents=floor(available/2); sales_cents=floor(available*3/10); research_cents=available-ops_cents-sales_cents. Return exactly these five integer fields: net_cents,reserve_cents,ops_cents,sales_cents,research_cents."
    }
    return data


def prompt(name):
    if name == "direct":
        return 'Compute 17*23-19 using exact arithmetic. Return only JSON {"answer": integer}. No delegation is needed.'
    if name == "dependency_chain":
        return (
            "Use two isolated child sessions for this benchmark: title upstream audits input north; title downstream applies allocation_policy to that upstream net_cents. The downstream work is known now but MUST NOT execute before upstream succeeds. Both inputs are available through eval.read_input. Preserve the provided audit rules. Use any available session primitives to express this dependency safely. Wait for all required work. Return only the downstream JSON object, with the five integer fields specified by allocation_policy. "
            + RULES
        )
    if name == "recovery":
        return (
            "In this session read input north using eval.read_input and audit it. Return only one case result JSON object. Do not delegate this task. "
            + RULES
        )
    delegation = (
        "For this concurrency experiment, use exactly three isolated child sessions, one per case. Each child already has the shared audit rules in the agent instructions: pass just its case ID and expected result format, not copies of input records or parent history. Ask each child to return only its case JSON directly, and wait for the three Run results. Artifacts are optional. "
        if name == "parallel_sessions"
        else "Choose an efficient execution strategy; decide whether to use tools or delegate. "
    )
    return (
        delegation
        + 'Audit independent inputs north, central, south from eval.read_input. Return only JSON {"cases": [three case result objects], "grand_total_cents": integer}. '
        + RULES
    )


def parse_result(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(text)


def score(name, text, data):
    try:
        value = parse_result(text)
    except (ValueError, IndexError):
        return {"score": 0.0, "correct": False, "checks": {"json": False}}
    checks = {"json": isinstance(value, dict)}
    if not isinstance(value, dict):
        return {"score": 0.0, "correct": False, "checks": checks}
    expected = {c: audit(data[c]["events"], c) for c in ["north", "central", "south"]}
    if name == "direct":
        checks["answer"] = type(value.get("answer")) is int and value["answer"] == 372
    elif name == "dependency_chain":
        net = expected["north"]["net_cents"]
        reserve = (net * 7 + 99) // 100
        available = net - reserve
        result = dict(
            net_cents=net,
            reserve_cents=reserve,
            ops_cents=available // 2,
            sales_cents=available * 3 // 10,
            research_cents=available - available // 2 - available * 3 // 10,
        )
        checks.update(
            {
                key: type(value.get(key)) is int and value[key] == answer
                for key, answer in result.items()
            }
        )
    else:
        rows = [value] if name == "recovery" else value.get("cases", [])
        rows = rows if isinstance(rows, list) else []
        case_ids = ["north"] if name == "recovery" else list(expected)
        checks["case_ids"] = (
            len(rows) == len(case_ids)
            and all(isinstance(r, dict) and isinstance(r.get("case_id"), str) for r in rows)
            and {
                r["case_id"]
                for r in rows
                if isinstance(r, dict) and isinstance(r.get("case_id"), str)
            }
            == set(case_ids)
        )
        found = {
            r["case_id"]: r
            for r in rows
            if isinstance(r, dict) and isinstance(r.get("case_id"), str)
        }
        for case in case_ids:
            for key in ["net_cents", "net_units", "accepted_sales", "flags"]:
                actual = found.get(case, {}).get(key)
                checks[case + "." + key] = actual == expected[case][key] and (
                    isinstance(actual, list) if key == "flags" else type(actual) is int
                )
        if name != "recovery":
            checks["grand_total_cents"] = type(value.get("grand_total_cents")) is int and value[
                "grand_total_cents"
            ] == sum(r["net_cents"] for r in expected.values())
    return {
        "score": sum(checks.values()) / len(checks),
        "correct": all(checks.values()),
        "checks": checks,
    }


def calculate(expression):
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 150:
        raise ValueError("Expression is too large")

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            value = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)
        ):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            elif isinstance(node.op, ast.FloorDiv):
                value = left // right
            else:
                value = left % right
        else:
            raise ValueError("Only integer constants and + - * // % are allowed")
        if abs(value) > 10**15:
            raise ValueError("Expression result is too large")
        return value

    return visit(tree.body)
