import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from moe.synthesize import synthesize


def specialist(name, recommendation):
    return {
        "agent": {"name": name, "specialty": name, "version": "1"},
        "analytical_question": "Should this organization run a pilot?",
        "general_et_finding": "The technology works under controlled conditions.",
        "application_finding": "The intended use needs workload-specific evidence.",
        "organization_specific_finding": "The organization lacks a local baseline.",
        "evidence": [{"claim": "Controlled trial", "source_or_reference": "Fixture",
                      "date_or_recency": "Synthetic", "evidence_type": "Fixture",
                      "notes": "Local applicability unknown"}],
        "contrary_evidence_or_limitations": ["The baseline is missing."],
        "confidence_and_uncertainty": "Low confidence in local performance.",
        "value_opportunity_implication": "Potential improvement.",
        "risk_governance_implication": "Consequences depend on the workload.",
        "recommendation_management_implication": recommendation,
        "change_monitoring_triggers": ["A measured local baseline"],
        "abstention_or_more_information_needed": ["Local error rates"],
    }


class SynthesisTest(unittest.TestCase):
    def test_cli_preserves_context_and_dissent(self):
        pilot = specialist("Application", "Run a limited pilot.")
        defer = specialist("Governance", "Defer pending an independent review.")
        defer["organization_specific_finding"] = "Independent review is required locally."
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for response in (pilot, defer):
                path = Path(directory) / f"{response['agent']['name']}.json"
                path.write_text(json.dumps(response), encoding="utf-8")
                paths.append(path)
            result = subprocess.run(
                [sys.executable, "-m", "moe.synthesize", *paths],
                check=True, capture_output=True, text=True,
            )
        report = json.loads(result.stdout)
        for field, findings in report["findings"].items():
            self.assertEqual(findings, [
                {"agent": response["agent"], "finding": response[field]}
                for response in (pilot, defer)
            ])
        for assessment, response in zip(report["assessments"], (pilot, defer), strict=True):
            self.assertEqual(
                assessment,
                {key: value for key, value in response.items() if key not in report["findings"]},
            )
        self.assertEqual(set(report), {"findings", "assessments"})

    def test_rejects_missing_context_or_uncertainty(self):
        response = specialist("Application", "Run a limited pilot.")
        for field in ("general_et_finding", "application_finding",
                      "organization_specific_finding", "confidence_and_uncertainty"):
            with self.subTest(field=field):
                incomplete = copy.copy(response)
                del incomplete[field]
                with self.assertRaisesRegex(ValueError, field):
                    synthesize([incomplete])

    def test_rejects_duplicate_specialists(self):
        response = specialist("Application", "Run a limited pilot.")
        with self.assertRaisesRegex(ValueError, "Duplicate specialist"):
            synthesize([response, response])
