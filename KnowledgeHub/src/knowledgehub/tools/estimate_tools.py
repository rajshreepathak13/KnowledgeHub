import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from pydantic import ValidationError

from knowledgehub.schemas.claims import RepairEstimateRequest
from knowledgehub.tools.tool_results import (
    tool_success,
    tool_failure,
)


DATA_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "synthetic_db"
    / "rate_card.json"
)


def calculate_repair_estimate(
    damage_type: str,
    vehicle_type: str,
    severity: str
):

    tool_name = "calculate_repair_estimate"

    try:
        request = RepairEstimateRequest(
            damage_type=damage_type,
            vehicle_type=vehicle_type,
            severity=severity
        )

    except ValidationError as exc:
        return tool_failure(
            tool_name=tool_name,
            error_code="INVALID_INPUT",
            message=str(exc)
        )

    try:
        with open(DATA_PATH, "r", encoding="utf-8") as file:
            rate_card = json.load(file)

    except (OSError, json.JSONDecodeError) as exc:
        return tool_failure(
            tool_name=tool_name,
            error_code="DATA_ERROR",
            message=str(exc)
        )

    damage = request.damage_type
    vehicle = request.vehicle_type
    severity = request.severity

    damage_types = rate_card["damage_types"]

    labour_rates = {
        key.lower(): value
        for key, value in rate_card["labour_rate_per_hour"].items()
    }

    severity_multipliers = rate_card["severity_multiplier"]

    if damage not in damage_types:
        return tool_failure(
            tool_name=tool_name,
            error_code="INVALID_DAMAGE_TYPE",
            message=f"Unsupported damage type: {damage}"
        )

    if vehicle not in labour_rates:
        return tool_failure(
            tool_name=tool_name,
            error_code="INVALID_VEHICLE_TYPE",
            message=f"Unsupported vehicle type: {vehicle}"
        )

    if severity not in severity_multipliers:
        return tool_failure(
            tool_name=tool_name,
            error_code="INVALID_SEVERITY",
            message=f"Unsupported severity: {severity}"
        )

    damage_data = damage_types[damage]

    parts = damage_data["parts"]

    labour_hours = Decimal(
        str(damage_data["labour_hours"])
    )

    labour_rate = Decimal(
        str(labour_rates[vehicle])
    )

    multiplier = Decimal(
        str(severity_multipliers[severity])
    )

    tax_rate = Decimal(
        str(rate_card["tax_rate"])
    )

    def round_money(value):
        return value.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    line_items = []

    parts_total = Decimal("0")

    for part_name, cost in parts.items():

        adjusted_cost = round_money(
            Decimal(str(cost)) * multiplier
        )

        parts_total += adjusted_cost

        line_items.append({
            "item": part_name,
            "type": "part",
            "amount": float(adjusted_cost)
        })

    labour_cost = round_money(
        labour_hours * labour_rate * multiplier
    )

    line_items.append({
        "item": "labour",
        "type": "labour",
        "hours": float(labour_hours),
        "rate_per_hour": float(labour_rate),
        "amount": float(labour_cost)
    })

    subtotal = parts_total + labour_cost

    tax_amount = round_money(
        subtotal * tax_rate
    )

    total = round_money(
        subtotal + tax_amount
    )

    return tool_success(
        tool_name=tool_name,
        data={
            "damage_type": damage,
            "vehicle_type": vehicle,
            "severity": severity,
            "rate_card_id": rate_card["rate_card_id"],
            "rate_card_version": rate_card["version"],
            "currency": rate_card["currency"],
            "line_items": line_items,
            "parts_total": float(parts_total),
            "labour_hours": float(labour_hours),
            "labour_rate_per_hour": float(labour_rate),
            "labour_total": float(labour_cost),
            "severity_multiplier": float(multiplier),
            "subtotal": float(subtotal),
            "tax_rate": float(tax_rate),
            "tax_amount": float(tax_amount),
            "total": float(total),
            "assumptions": [
                "Parts and labour are adjusted using the severity multiplier.",
                "Tax is applied to the adjusted subtotal.",
                "Estimate is indicative and based on synthetic rate-card data.",
                "Final settlement and repair authorization require review."
            ],
            "assessment_type": "preliminary"
        }
    )