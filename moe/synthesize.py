"""Assemble a case report from specialist JSON responses for that same case.

Usage: python -m moe.synthesize specialist_a.json specialist_b.json
Each file must be a response for the same intake. The frozen response format
does not carry a case identifier, so the caller supplies the case boundary.
"""

import argparse
import json
from pathlib import Path


FINDING_FIELDS = (
    "general_et_finding",
    "application_finding",
    "organization_specific_finding",
)
ASSESSMENT_FIELDS = (
    "analytical_question",
    "evidence",
    "contrary_evidence_or_limitations",
    "confidence_and_uncertainty",
    "value_opportunity_implication",
    "risk_governance_implication",
    "recommendation_management_implication",
    "change_monitoring_triggers",
    "abstention_or_more_information_needed",
)
LIST_FIELDS = {
    "evidence",
    "contrary_evidence_or_limitations",
    "change_monitoring_triggers",
    "abstention_or_more_information_needed",
}


def synthesize(responses):
    """Group findings by level and preserve every attributed assessment."""
    report = {"findings": {field: [] for field in FINDING_FIELDS}, "assessments": []}
    seen = set()
    for index, response in enumerate(responses, start=1):
        if not isinstance(response, dict):
            raise ValueError(f"Response {index} must be an object")
        agent = response.get("agent")
        if not isinstance(agent, dict) or any(
            not isinstance(agent.get(field), str) or not agent[field].strip()
            for field in ("name", "specialty", "version")
        ):
            raise ValueError(f"Response {index} must identify its specialist")
        identity = (agent["name"], agent["specialty"])
        if identity in seen:
            raise ValueError(f"Duplicate specialist: {identity[0]}")
        seen.add(identity)

        for field in (*FINDING_FIELDS, *ASSESSMENT_FIELDS):
            value = response.get(field)
            if field in LIST_FIELDS:
                valid = isinstance(value, list)
                if valid and field != "evidence":
                    valid = all(isinstance(item, str) for item in value)
                if valid and field == "evidence":
                    valid = all(
                        isinstance(item, dict) and all(
                            isinstance(item.get(key), str)
                            for key in ("claim", "source_or_reference", "date_or_recency",
                                        "evidence_type", "notes")
                        )
                        for item in value
                    )
            else:
                valid = isinstance(value, str) and bool(value.strip())
            if not valid:
                raise ValueError(f"Response {index} has a missing or invalid {field}")

        for field in FINDING_FIELDS:
            report["findings"][field].append({"agent": agent, "finding": response[field]})
        report["assessments"].append({
            "agent": agent,
            **{field: response[field] for field in ASSESSMENT_FIELDS},
        })

    if not seen:
        raise ValueError("At least one specialist response is required")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report = synthesize(
            json.loads(path.read_text(encoding="utf-8")) for path in args.responses
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
