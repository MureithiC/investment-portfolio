"""What-if projection by asset class. Growth is a fixed assumed rate, not a forecast."""
from rest_framework import serializers


class ClassAssumption(serializers.Serializer):
    label = serializers.CharField(max_length=100)
    annual_return_pct = serializers.FloatField(min_value=-100, max_value=200)
    shock_pct = serializers.FloatField(min_value=-100, max_value=500, default=0)
    target_weight_pct = serializers.FloatField(min_value=0, max_value=100, required=False, allow_null=True)


class ScenarioInput(serializers.Serializer):
    months = serializers.IntegerField(min_value=1, max_value=480)
    lump_sum = serializers.FloatField(min_value=0, max_value=1e13, default=0)
    monthly_contribution = serializers.FloatField(min_value=0, max_value=1e12, default=0)
    assumptions = ClassAssumption(many=True, allow_empty=False, max_length=50)

    def validate_assumptions(self, rows):
        if len({r["label"] for r in rows}) != len(rows):
            raise serializers.ValidationError("Each asset class can appear only once.")
        weights = [r.get("target_weight_pct") for r in rows]
        if any(w is not None for w in weights):
            if any(w is None for w in weights):
                raise serializers.ValidationError("Give every asset class a target share, or none.")
            if abs(sum(weights) - 100) > 0.1:
                raise serializers.ValidationError(f"Target shares must add up to 100% (now {sum(weights):g}%).")
        return rows


def simulate(current, data):
    """current: {asset class label: value in base currency}"""
    rows = {r["label"]: r for r in data["assumptions"]}
    unknown = set(current) - set(rows)
    if unknown:
        raise serializers.ValidationError({"assumptions": f"Missing: {', '.join(sorted(unknown))}."})

    baseline = {k: current.get(k, 0.0) for k in rows}
    growth = {k: (1 + r["annual_return_pct"] / 100) ** (1 / 12) for k, r in rows.items()}
    shocked = {k: v * (1 + rows[k]["shock_pct"] / 100) for k, v in baseline.items()}
    total = sum(shocked.values())

    if next(iter(rows.values())).get("target_weight_pct") is not None:
        weights = {k: r["target_weight_pct"] / 100 for k, r in rows.items()}
        scenario = {k: total * w for k, w in weights.items()}  # move money once, at the start
    else:
        weights = {k: v / total if total else 1 / len(rows) for k, v in shocked.items()}
        scenario = dict(shocked)
    scenario = {k: v + data["lump_sum"] * weights[k] for k, v in scenario.items()}

    points = [{"month": 0, "baseline": sum(baseline.values()), "scenario": sum(scenario.values())}]
    for month in range(1, data["months"] + 1):
        baseline = {k: v * growth[k] for k, v in baseline.items()}
        # Contributions arrive at the end of each month.
        scenario = {k: v * growth[k] + data["monthly_contribution"] * weights[k] for k, v in scenario.items()}
        points.append({"month": month, "baseline": sum(baseline.values()), "scenario": sum(scenario.values())})
    added = data["lump_sum"] + data["monthly_contribution"] * data["months"]
    return {
        "points": points,
        "added": added,
        "growth": points[-1]["scenario"] - points[0]["baseline"] - added,
        "final_allocation": [{"label": k, "value": v} for k, v in scenario.items()],
    }
