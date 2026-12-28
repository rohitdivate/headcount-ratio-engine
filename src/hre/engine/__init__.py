"""Deterministic monthly simulation. Keep a restorable state at each close."""

from collections import defaultdict
from copy import deepcopy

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
    return sum(p["fte"] for p in rows)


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
        self.actual = []
        for m in self.history:
            for p in self.roster:
                if self.active(p, m) and p["status"] not in ("open", "signed"):
                    self.actual.append(self.pay(p, m, False))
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
            p = rows[0]
            self.counts[k] = total(rows)
            peers = [
                a
                for a in rows
                if all(a[z] == p[z] for z in ("country", "currency", "level"))
            ]
            self.templates[k] = dict(
                p,
                **{
                    f: sum(a[f] * a["fte"] for a in peers) / total(peers)
                    for f in ("base", "variable")
                },
            )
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
                        / (1 + self.c["scenarios"]["base"]["growth"])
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
        for p in self.roster:
            if p["status"] in ("open", "signed") or p["start_date"] >= self.start:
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
        return dict(
            people=deepcopy(self.opening),
            queue=queue,
            losses=[],
            seq=0,
            reserved=[p["employee_id"] for p in self.roster],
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
                count = sum(
                    total(by_role[key(p)]) + len(pending[key(p)])
                    for p in roles
                    if p["track"] == "IC"
                )
                for k in manager:
                    minimum = managers(count, 0, self.bounds(team))[0] / len(manager)
                    ahead[k] = max(ahead[k], minimum)
                    if total(by_role[k]) < minimum:
                        need = need.copy()
                        need[k] = max(need[k], minimum)
            for k, p in self.templates.items():
                active = total(by_role[k])
                planned = sum(x["due"] <= future for x in pending[k])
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
                    remaining.append(req)
                    continue
                if (
                    "person" not in req
                    and total(by_role[k]) + started[k] >= need[k] - 1e-8
                    and template["track"] != "Manager"
                ):
                    continue
                if limit is not None and used[team] >= limit:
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
                            queued=sum(x["due"] <= m for x in queued[k]),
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
