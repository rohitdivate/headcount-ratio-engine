"""Deterministic monthly simulation. Keep a restorable state at each close."""

from collections import defaultdict
from copy import deepcopy
from math import fsum

from hre import ORG
from hre.comp import cost
from hre.io import gap, shift

from .rules import absorb, attrition, gain, hires, lag, managers, required


def path(r):
    return "/".join(r[x] for x in ORG if r.get(x))


def key(r):
    return path(r) + "|" + r["role"] + "|" + r["track"]


def group(rows, func=key):
    out = defaultdict(list)
    for p in rows:
        out[func(p)].append(p)
    return out


def total(rows):
    return fsum(p["fte"] for p in rows)


def profile(p):
    return p["country"], p["currency"], p["level"]


def hiring_template(rows):
    # Preserve a real market and grade. A stable tie break is independent of row order.
    cohorts = group(rows, profile)
    selected = min(cohorts, key=lambda k: (-total(cohorts[k]), k))
    peers = cohorts[selected]
    return dict(
        peers[0],
        **{
            f: fsum(x[f] * x["fte"] for x in peers) / total(peers)
            for f in ("base", "variable")
        },
    )


def positions(roster):
    """Expand only future cohorts. Active buckets retain fractional survivors."""
    used = {p["employee_id"] for p in roster}
    for p in roster:
        seats = int(p["fte"])
        for i in range(seats):
            candidate = p["employee_id"]
            if seats > 1:
                candidate += f"#{i + 1}"
                while candidate in used:
                    candidate += "#"
                used.add(candidate)
            yield dict(p, employee_id=candidate, headcount=1, fte=1.0)


def baseline(months):
    n = 12 if len(months) >= 12 else min(3, len(months))
    if n == 0:
        raise ValueError("drivers row 2 column month: history required")
    return months[-n:], "T12M" if n == 12 else f"Fallback to {n} history months"


class Model:
    def __init__(self, tables, c, scenario):
        self.c = deepcopy(c)
        self.s = c["scenarios"][scenario]
        self.start = c["start"]
        self.months = [shift(self.start, i) for i in range(c["months"])]
        self.fx = {(r["month"], r["currency"]): r["rate"] for r in tables["fx"]}
        self.drivers = {
            (r.get("scope", ""), r["driver"], r["month"]): r["value"]
            for r in tables["drivers"]
        }
        for r in tables.get("overrides", []):
            self.c.setdefault("overrides", {}).setdefault(r["role"], {})[r["month"]] = (
                r["value"]
            )
        self.history = sorted(
            {m for _, d, m in self.drivers if m < self.start and d != "attainment"}
        )
        self.window, self.note = baseline(self.history)
        self.roster = []
        self.contracts = list(tables.get("contractors", []))
        for r in tables["roster"]:
            if r["employment_type"].lower() == "contractor":
                for m in self.history + self.months:
                    if self.active(r, m):
                        self.contracts.append(
                            dict(r, month=m, spend=(r["base"] + r["variable"]) / 12)
                        )
                continue
            self.roster.append(dict(r, fte=float(r.get("headcount", 1))))
        self.roster.sort(key=lambda p: (key(p), profile(p), p["employee_id"]))
        self.actual = []
        for m in self.history:
            for p in self.roster:
                if self.active(p, m) and p["status"] not in ("open", "signed"):
                    self.actual.append(self.pay(p, m, False))
        if tables.get("history"):
            self.apply_history(tables["history"])
        self.opening = [
            p
            for p in self.roster
            if self.active(p, self.history[-1])
            and p["status"] not in ("open", "signed")
        ]
        self.groups = group(self.opening)
        self.ratios = {}
        self.templates = {}
        self.counts = {}
        previous = group([p for p in self.actual if p["month"] in self.window])
        for k, rows in self.groups.items():
            p = self.templates[k] = hiring_template(rows)
            self.counts[k] = total(rows)
            if self.kind(p) == "ratio":
                self.ratios[k] = sum(self.value(p, m) for m in self.window) / total(
                    previous[k]
                )
        for p in self.roster:
            if (
                p["status"] in ("open", "signed") or p["start_date"] >= self.start
            ) and key(p) not in self.templates:
                self.templates[key(p)] = p
                self.counts[key(p)] = 0
                rule = c.get("roles", {}).get(p["role"], {})
                self.ratios[key(p)] = rule.get("ratio", 0)
        self.teams = group(self.templates.values(), path)
        for team, roles in self.teams.items():
            if not any(p["track"] == "Manager" for p in roles):
                # A team can start without a manager. Use its senior IC as the pay proxy.
                source = max(roles, key=lambda p: p["level"])
                template = dict(
                    source, role="Team manager", track="Manager", level="L5"
                )
                template.update(self.bounds(team).get("template", {}))
                self.templates[key(template)] = template
                self.counts[key(template)] = 0
                roles.append(template)
        self.n0 = total(self.opening)
        self.demand_cache = {}

    def apply_history(self, rows):
        """Replace opening cash with paid costs for an exact roster-month panel."""
        months = self.history[-12:]
        panel = {
            (p["month"], p["employee_id"]): p
            for p in self.actual
            if p["month"] in months
        }
        seen = set()
        for n, row in enumerate(rows, 2):
            key = row["month"], row["employee_id"]
            if key[0] in self.history[:-12]:
                continue
            if key not in panel or key in seen:
                raise ValueError(
                    f"history row {n} column employee_id: expected a unique active roster match for {key[0]}"
                )
            seen.add(key)
            p = panel[key]
            if abs(row["fx"] - p["fx"]) > 1e-10:
                raise ValueError(
                    f"history row {n} column fx: must agree with monthly FX table"
                )
            if row.get("fte", p["fte"]) != p["fte"]:
                raise ValueError(
                    f"history row {n} column fte: must agree with roster exposure"
                )
            p.update(local=row["local"], cash=row["local"] * row["fx"] * p["fte"])
        if missing := sorted(panel.keys() - seen):
            raise ValueError(
                f"history row 2 column employee_id: {len(missing)} missing roster months, first in {missing[0][0]}"
            )

    @staticmethod
    def active(p, m):
        return p["start_date"] <= m and (not p.get("end_date") or p["end_date"] > m)

    def kind(self, p):
        if p["track"] == "Manager":
            return "manager"
        if p["division"] in self.c["leverage"]:
            return "leverage"
        return "ratio"

    def value(self, p, m, driver=None):
        name = driver or self.c.get("roles", {}).get(p["role"], {}).get(
            "driver", self.c["default_driver"]
        )
        m = max(self.history[0], min(m, self.months[-1]))
        org = path(p).split("/")
        scopes = (
            ["/".join(org[:i]) for i in range(len(org), 0, -1)]
            + list(reversed(org))
            + [""]
        )
        for scope in scopes:
            if (scope, name, m) in self.drivers:
                value = self.drivers[scope, name, m]
                if m >= self.start and name != "attainment":
                    value *= (
                        (1 + self.s["growth"])
                        / (
                            1
                            + self.c.get(
                                "driver_growth_basis",
                                self.c["scenarios"]["base"]["growth"],
                            )
                        )
                    ) ** ((gap(m, self.start) + 1) / 12)
                return value
        if name == "attainment":
            return 1.0
        raise ValueError(f"drivers row {m} column value: missing {name} for {path(p)}")

    def pay(self, p, m, plan):
        return cost(
            p,
            m,
            self.c,
            self.fx[m, p["currency"]],
            self.value(p, m, "attainment"),
            plan,
        )

    def demand(self, m, enabled):
        if (m, enabled) in self.demand_cache:
            return self.demand_cache[m, enabled]
        need = {}
        metrics = {}
        for k, p in self.templates.items():
            if self.kind(p) != "ratio":
                continue
            rule = self.c.get("roles", {}).get(p["role"], {})
            x = self.value(p, shift(m, rule.get("shift", 0)))
            regular, ai = gain(p["role"], m, self.c, self.s, enabled)
            ratio = rule.get("ratio", self.ratios[k])
            need[k] = required(x, ratio, regular, ai, rule) if ratio else self.counts[k]
            metrics[k] = dict(
                driver=rule.get("driver", self.c["default_driver"]),
                value=x,
                ratio=ratio,
                regular=regular,
                ai=ai,
            )
        # Solve simultaneous share and step rules against planned total, including managerial capacity.
        estimate = self.n0
        for _ in range(60):
            for division, rule in self.c["leverage"].items():
                keys = [
                    k
                    for k, p in self.templates.items()
                    if p["division"] == division and p["track"] == "IC"
                ]
                base = sum(self.counts[k] for k in keys)
                if not base:
                    need.update(dict.fromkeys(keys, 0.0))
                    continue
                mgr = sum(
                    self.counts[k]
                    for k, p in self.templates.items()
                    if p["division"] == division and p["track"] == "Manager"
                )
                goal = (
                    max(0, estimate * rule["share"] - mgr)
                    if "share" in rule
                    else base + int(max(0, estimate - self.n0) / rule["step"])
                )
                for k in keys:
                    need[k] = goal * self.counts[k] / base
            for team, roles in self.teams.items():
                ics = sum(need[key(r)] for r in roles if r["track"] == "IC")
                mgrs = [key(r) for r in roles if r["track"] == "Manager"]
                for k in mgrs:
                    need[k] = managers(ics, 0, self.bounds(team))[0] / len(mgrs)
            new = sum(need.values())
            if abs(new - estimate) < 1e-6:
                break
            estimate = new
        self.demand_cache[m, enabled] = need, metrics
        return need, metrics

    def bounds(self, team):
        return self.c.get("spans", {}).get(team, self.c["span"])

    def rate(self, p):
        rates = self.c.get("attrition_rates", {})
        annual = rates.get(
            "|".join(p[k] for k in ("role", "level", "country")),
            rates.get(p["role"], self.s["attrition"]),
        )
        return attrition(annual)

    def initial(self):
        queue = []
        future = [
            p
            for p in self.roster
            if p["status"] in ("open", "signed") or p["start_date"] >= self.start
        ]
        for p in positions(future):
            due = max(
                shift(self.start, self.s["lead"]),
                p.get("expected_start") or p["start_date"],
            )
            queue.append(
                dict(
                    key=key(p),
                    due=due,
                    request=self.start,
                    person=p,
                    reason=p["status"],
                )
            )
        queue.sort(
            key=lambda q: (
                q["due"],
                q["reason"] == "open",
                q["key"],
                q["person"]["employee_id"],
            )
        )
        return dict(
            people=deepcopy(self.opening),
            queue=queue,
            losses=[],
            seq=0,
            reserved=[p["employee_id"] for p in self.roster]
            + [q["person"]["employee_id"] for q in queue],
        )

    def run(self, enabled=True, state=None, after=None):
        state = deepcopy(state or self.initial())
        ledger = []
        metrics = []
        snapshots = {}
        events = []
        for m in self.months:
            if after and m <= after:
                continue
            people = state["people"]
            queue = state["queue"]
            lead = self.s["lead"]
            future = min(self.months[-1], shift(m, lead))
            need, details = self.demand(m, enabled)
            ahead = self.demand(future, enabled)[0].copy()
            by_role = group(people)
            losses = defaultdict(float)
            for p in people:
                loss = p["fte"] * (self.rate(p) if self.active(p, m) else 1)
                p["fte"] -= loss
                losses[key(p)] += loss
                if loss:
                    state["losses"].append(
                        dict(
                            key=key(p),
                            due=shift(m, max(lead, lag(p["level"], self.c))),
                            fte=loss,
                        )
                    )
            people[:] = [p for p in people if p["fte"] > 1e-10]
            locked = defaultdict(float)
            state["losses"] = [x for x in state["losses"] if x["due"] > future]
            for x in state["losses"]:
                locked[x["key"]] += x["fte"]
            pending = group(queue, lambda x: x["key"])
            for team, roles in self.teams.items():
                manager = [key(p) for p in roles if p["track"] == "Manager"]
                # Count only openings that can fill a real IC gap by the look-ahead month.
                count = 0
                for role in roles:
                    if role["track"] != "IC":
                        continue
                    bucket = key(role)
                    staff = total(by_role[bucket])
                    ready = sum(x["due"] <= future for x in pending[bucket])
                    count += staff + min(
                        ready, hires(ahead[bucket], staff + locked[bucket])
                    )
                for k in manager:
                    minimum = managers(count, 0, self.bounds(team))[0] / len(manager)
                    ahead[k] = max(ahead[k], minimum)
                    if total(by_role[k]) < minimum:
                        need = need.copy()
                        need[k] = max(need[k], minimum)
            for k in sorted(self.templates):
                active = total(by_role[k])
                planned = len(pending[k])
                n = hires(ahead[k], active + locked[k] + planned)
                if active > need[k] + 1e-8 or shift(m, lead) > self.months[-1]:
                    n = 0
                for _ in range(n):
                    queue.append(
                        dict(
                            key=k,
                            request=m,
                            due=future,
                            reason="replacement"
                            if active + planned < self.counts[k]
                            else "growth",
                        )
                    )
            started = defaultdict(int)
            delayed = defaultdict(int)
            used = defaultdict(int)
            remaining = []
            held = defaultdict(int)
            for req in queue:
                k = req["key"]
                template = self.templates[k]
                cap = self.c.get("recruiting_cap")
                team = (
                    self.c.get("recruiters", {}).get(
                        path(template), template["division"]
                    )
                    if isinstance(cap, dict)
                    else "*"
                )
                limit = cap.get(team) if isinstance(cap, dict) else cap
                if req["due"] > m:
                    req["status"] = "scheduled"
                    remaining.append(req)
                    continue
                if total(by_role[k]) + started[k] >= need[k] - 1e-8:
                    # An identified seat stays visible for review if demand recedes.
                    if "person" in req:
                        req["status"] = "held for demand"
                        held[k] += 1
                        remaining.append(req)
                    continue
                if limit is not None and used[team] >= limit:
                    req["status"] = "recruiting queue"
                    remaining.append(req)
                    continue
                used[team] += 1
                started[k] += 1
                state["seq"] += 1
                while f"H{state['seq']:06}" in state.get("reserved", []):
                    state["seq"] += 1
                p = dict(
                    req.get(
                        "person", dict(template, employee_id=f"H{state['seq']:06}")
                    ),
                    start_date=m,
                    end_date="",
                    status="active",
                    fte=1.0,
                    ytd=0.0,
                )
                people.append(p)
                if req["due"] < m:
                    delayed[k] += 1
                events.append(
                    {x: req[x] for x in ("request", "due", "reason")}
                    | dict(
                        month=m,
                        employee_id=p["employee_id"],
                        bucket=k,
                        delay=gap(m, req["due"]),
                    )
                )
            state["queue"] = remaining
            rows = [self.pay(p, m, True) for p in people]
            ledger.extend(rows)
            buckets = group(rows)
            queued = group(remaining, lambda r: r["key"])
            for team, roles in self.teams.items():
                staff = [a for r in roles for a in buckets[key(r)]]
                ics = total([p for p in staff if p["track"] == "IC"])
                mgr = total(staff) - ics
                goal, flag = managers(ics, mgr, self.bounds(team))
                for p in roles:
                    k = key(p)
                    active = total(buckets[k])
                    target = (
                        need[k]
                        if p["track"] == "IC"
                        else goal / sum(r["track"] == "Manager" for r in roles)
                    )
                    metrics.append(
                        {x: p[x] for x in (*ORG, "role", "track")}
                        | details.get(k, {})
                        | dict(
                            month=m,
                            method=self.kind(p),
                            fte=active,
                            required=target,
                            capacity=sum(x["capacity"] for x in buckets[k]),
                            attrition=losses[k],
                            starts=started[k],
                            pending=len(queued[k]),
                            queued=sum(x["due"] <= m for x in queued[k]) - held[k],
                            held=held[k],
                            delayed=delayed[k],
                            surplus=max(0, active - target),
                            absorb_months=absorb(active, target, self.rate(p)),
                            span=ics / mgr if mgr else None,
                            span_flag="below"
                            if flag
                            else ("above" if mgr < goal - 1e-8 else ""),
                        )
                    )
            if enabled:
                snapshots[m] = deepcopy(state)
        return ledger, metrics, snapshots, events
