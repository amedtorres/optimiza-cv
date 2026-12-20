import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch

import cv_match


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "cv_match.py"


class NormalizeTextTests(unittest.TestCase):
    def test_ignores_case_and_whitespace(self):
        self.assertEqual(
            cv_match.normalize_text("  PyTHON\t  Developer \n"),
            "python developer",
        )


class FindEvidenceTests(unittest.TestCase):
    def test_exact_match_returns_first_cv_line_and_stripped_text(self):
        evidence = cv_match.find_evidence(
            "  Python   Developer ",
            ["SQL Engineer", "  PYTHON developer  ", "Python Developer"],
        )
        self.assertEqual(evidence, (2, "PYTHON developer"))

    def test_missing_requirement_returns_none(self):
        self.assertIsNone(
            cv_match.find_evidence("Docker", ["Python", "SQL"])
        )

    def test_empty_requirement_returns_none(self):
        self.assertIsNone(cv_match.find_evidence("  \t ", ["Python"]))

    def test_does_not_infer_synonyms(self):
        self.assertIsNone(
            cv_match.find_evidence(
                "Machine Learning",
                ["ML experience", "Artificial Intelligence"],
            )
        )
        self.assertIsNone(
            cv_match.find_evidence("PostgreSQL", ["MySQL"])
        )

    def test_does_not_infer_experience_from_implicit_evidence(self):
        self.assertIsNone(
            cv_match.find_evidence("5 years of Python", ["Python"])
        )


class SplitSectionsTests(unittest.TestCase):
    def test_splits_cv_and_requirements_and_preserves_original_lines(self):
        cv_lines, requirements = cv_match.split_sections(
            "=== CV ===\n"
            "  Python Developer  \n"
            "\n"
            "SQL\n"
            "=== JOB REQUIREMENTS ===\n"
            "Python\n"
            "   \n"
            "Docker\n"
        )
        self.assertEqual(cv_lines, ["  Python Developer  ", "SQL"])
        self.assertEqual(requirements, ["Python", "Docker"])

    def test_empty_sections_return_empty_lists(self):
        cv_lines, requirements = cv_match.split_sections(
            "=== CV ===\n"
            "=== JOB REQUIREMENTS ===\n"
        )
        self.assertEqual(cv_lines, [])
        self.assertEqual(requirements, [])

    def test_whitespace_only_entries_are_ignored(self):
        cv_lines, requirements = cv_match.split_sections(
            "=== CV ===\n"
            "  \t\n"
            "=== JOB REQUIREMENTS ===\n"
            "\t  \n"
        )
        self.assertEqual(cv_lines, [])
        self.assertEqual(requirements, [])

    def test_end_marker_stops_requirements_and_ignores_trailing_text(self):
        cv_lines, requirements = cv_match.split_sections(
            "preamble\n"
            "=== CV ===\n"
            "Python Developer\n"
            "=== JOB REQUIREMENTS ===\n"
            "Python\n"
            "=== END REQUIREMENTS ===\n"
            "This is not a requirement\n"
        )
        self.assertEqual(cv_lines, ["Python Developer"])
        self.assertEqual(requirements, ["Python"])


class DelimitedInputTests(unittest.TestCase):
    def test_requires_both_markers_in_order(self):
        self.assertTrue(
            cv_match.has_delimited_sections(
                "=== CV ===\nPython\n=== JOB REQUIREMENTS ===\nPython\n"
            )
        )
        self.assertFalse(cv_match.has_delimited_sections("Python\n"))
        self.assertFalse(
            cv_match.has_delimited_sections(
                "=== JOB REQUIREMENTS ===\nPython\n=== CV ===\nPython\n"
            )
        )


class CompareTests(unittest.TestCase):
    def test_exact_case_and_whitespace_matches(self):
        matched, unmatched = cv_match.compare(
            ["  PyTHON Developer  ", "SQL"],
            ["python   developer", "Docker"],
        )
        self.assertEqual(
            matched,
            [("python   developer", 1, "PyTHON Developer")],
        )
        self.assertEqual(unmatched, ["Docker"])

    def test_missing_requirements_are_unmatched(self):
        matched, unmatched = cv_match.compare(
            ["Python"],
            ["Python", "Docker", "Kubernetes"],
        )
        self.assertEqual(matched, [("Python", 1, "Python")])
        self.assertEqual(unmatched, ["Docker", "Kubernetes"])

    def test_empty_cv_returns_all_nonempty_requirements_as_unmatched(self):
        matched, unmatched = cv_match.compare([], ["Python", "SQL"])
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, ["Python", "SQL"])

    def test_empty_requirements_returns_no_matches_or_unmatched(self):
        matched, unmatched = cv_match.compare(["Python", "SQL"], [])
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, [])

    def test_whitespace_only_entries_are_not_reported(self):
        matched, unmatched = cv_match.compare(
            ["  ", "\t"],
            [" ", " \t "],
        )
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, [])


class GUIIndependentHandlerTests(unittest.TestCase):
    def test_handler_uses_shared_compare_logic_and_returns_citations(self):
        state, matched, unmatched = cv_match.compare_text(
            "Experienced Python developer\nSQL",
            "Python developer\nDocker",
        )

        self.assertEqual(state, "Compared 2 requirements: 1 matched, 1 unmatched.")
        self.assertEqual(
            matched,
            [("Python developer", 1, "Experienced Python developer")],
        )
        self.assertEqual(unmatched, ["Docker"])

    def test_handler_handles_both_blank_inputs_clearly(self):
        state, matched, unmatched = cv_match.compare_text(" \n\t", "")

        self.assertEqual(state, "Enter CV entries and job requirements.")
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, [])

    def test_handler_handles_missing_cv_or_requirements(self):
        state, matched, unmatched = cv_match.compare_text("", "Docker")
        self.assertEqual(state, "Enter at least one CV entry.")
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, ["Docker"])

        state, matched, unmatched = cv_match.compare_text("Python", "")
        self.assertEqual(state, "Enter at least one job requirement.")
        self.assertEqual(matched, [])
        self.assertEqual(unmatched, [])

    def test_result_presentation_has_visible_sections_and_evidence(self):
        state, matched, unmatched = cv_match.compare_text(
            "Python developer",
            "Python\nDocker",
        )

        presentation = cv_match.format_result_presentation(
            state, matched, unmatched
        )
        self.assertIn("MATCHED REQUIREMENTS", presentation)
        self.assertIn("Evidence (CV line 1): Python developer", presentation)
        self.assertIn("UNMATCHED REQUIREMENTS\n- Docker", presentation)

    def test_interface_status_is_in_spanish(self):
        state = cv_match.format_gui_status(
            "Python developer",
            "Python\nDocker",
            [("Python", 1, "Python developer")],
            ["Docker"],
        )
        self.assertEqual(
            state,
            "Requisitos comparados: 2; encontrados: 1; sin coincidencia: 1.",
        )

    def test_interface_status_explains_missing_inputs_in_spanish(self):
        self.assertEqual(
            cv_match.format_gui_status("", "", [], []),
            "Escribe al menos una línea del CV y un requisito.",
        )


class SemanticComparisonTests(unittest.TestCase):
    def test_deterministic_matches_skip_ollama(self):
        with patch.object(
            cv_match, "_request_ollama", return_value=(False, "")
        ) as request:
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Python developer\nSQL", "Python developer\nDocker"
            )

        request.assert_called_once_with(
            "Python developer\nSQL", "Docker"
        )
        self.assertEqual(
            matched, [("Python developer", 1, "Python developer")]
        )
        self.assertEqual(unmatched, ["Docker"])
        self.assertIsNone(warning)

    def test_semantic_equivalence_requires_exact_cv_evidence(self):
        with patch.object(
            cv_match,
            "_request_ollama",
            return_value=(True, "Carnet de conducir y coche propio"),
        ) as request:
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Experiencia profesional\nCarnet de conducir y coche propio",
                "Carnet de coche",
            )

        request.assert_called_once_with(
            "Experiencia profesional\nCarnet de conducir y coche propio",
            "Carnet de coche",
        )
        self.assertEqual(
            matched,
            [
                (
                    "Carnet de coche",
                    2,
                    "Carnet de conducir y coche propio",
                )
            ],
        )
        self.assertEqual(unmatched, [])
        self.assertIsNone(warning)

    def test_empty_inputs_do_not_call_ollama(self):
        with patch.object(cv_match, "_request_ollama") as request:
            cases = [
                ("", ""),
                ("", "Python"),
                ("Python", ""),
                (" \n ", "  \t "),
            ]
            for cv_text, requirements_text in cases:
                with self.subTest(cv=cv_text, requirements=requirements_text):
                    matched, unmatched, warning = (
                        cv_match.compare_text_with_semantics(
                            cv_text, requirements_text
                        )
                    )
                    self.assertEqual(matched, [])
                    self.assertEqual(
                        unmatched,
                        [line.strip() for line in requirements_text.splitlines()
                         if line.strip()],
                    )
                    self.assertIsNone(warning)

        request.assert_not_called()

    def test_negative_response_never_adds_evidence(self):
        with patch.object(
            cv_match, "_request_ollama", return_value=(False, "invented phrase")
        ):
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Carnet de conducir y coche propio", "Carnet de coche"
            )

        self.assertEqual(matched, [])
        self.assertEqual(unmatched, ["Carnet de coche"])
        self.assertIsNone(warning)

    def test_partial_semantic_results_are_discarded_after_model_failure(self):
        with patch.object(
            cv_match,
            "_request_ollama",
            side_effect=[
                (True, "Carnet de conducir y coche propio"),
                cv_match.OllamaError("model error"),
            ],
        ):
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Carnet de conducir y coche propio\nPython",
                "Carnet de coche\nPython experience",
            )

        self.assertEqual(matched, [])
        self.assertEqual(
            unmatched, ["Carnet de coche", "Python experience"]
        )
        self.assertIn("Ollama no está disponible", warning)

    def test_fabricated_evidence_is_rejected(self):
        with patch.object(
            cv_match,
            "_request_ollama",
            return_value=(True, "Carnet de coche y moto"),
        ):
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Carnet de conducir y coche propio", "Carnet de coche"
            )

        self.assertEqual(matched, [])
        self.assertEqual(unmatched, ["Carnet de coche"])
        self.assertIsNone(warning)

    def test_ollama_failure_falls_back_to_deterministic_results_and_warns(self):
        with patch.object(
            cv_match._OLLAMA_OPENER,
            "open",
            side_effect=URLError("connection refused"),
        ):
            matched, unmatched, warning = cv_match.compare_text_with_semantics(
                "Python\nCarnet de conducir y coche propio",
                "Python\nCarnet de coche",
            )

        self.assertEqual(matched, [("Python", 1, "Python")])
        self.assertEqual(unmatched, ["Carnet de coche"])
        self.assertIn("Ollama no está disponible", warning)
        self.assertIn("solo las coincidencias deterministas", warning)

    def test_local_request_uses_configured_model_and_loopback_endpoint(self):
        response_body = json.dumps(
            {
                "response": json.dumps(
                    {"match": True, "evidence": "coche propio"}
                )
            }
        ).encode("utf-8")
        response = io.BytesIO(response_body)

        with patch.dict("os.environ", {"OLLAMA_MODEL": "test-model"}):
            with patch.object(
                cv_match._OLLAMA_OPENER, "open", return_value=response
            ) as open_local:
                result = cv_match._request_ollama(
                    "coche propio", "Carnet de coche"
                )

        request = open_local.call_args.args[0]
        self.assertEqual(request.full_url, cv_match.OLLAMA_GENERATE_URL)
        self.assertEqual(
            request.full_url, "http://127.0.0.1:11434/api/generate"
        )
        self.assertEqual(
            json.loads(request.data.decode("utf-8"))["model"], "test-model"
        )
        self.assertEqual(result, (True, "coche propio"))

    def test_invalid_model_json_or_schema_falls_back_and_warns(self):
        responses = [
            "not json",
            json.dumps(
                {"match": True, "evidence": "Python", "unexpected": "field"}
            ),
        ]
        for model_output in responses:
            with self.subTest(model_output=model_output):
                response = io.BytesIO(
                    json.dumps({"response": model_output}).encode("utf-8")
                )
                with patch.object(
                    cv_match._OLLAMA_OPENER, "open", return_value=response
                ):
                    matched, unmatched, warning = (
                        cv_match.compare_text_with_semantics("Python", "Docker")
                    )

                self.assertEqual(matched, [])
                self.assertEqual(unmatched, ["Docker"])
                self.assertIn("Ollama no está disponible", warning)


class PrintResultsTests(unittest.TestCase):
    def test_prints_matched_evidence_and_unmatched_requirements(self):
        output = io.StringIO()
        with redirect_stdout(output):
            cv_match.print_results(
                [("Python", 2, "Experienced Python developer")],
                ["Docker"],
            )

        self.assertEqual(
            output.getvalue(),
            "MATCHED REQUIREMENTS\n"
            "- Python\n"
            "  Evidence (CV line 2): Experienced Python developer\n"
            "\n"
            "UNMATCHED REQUIREMENTS\n"
            "- Docker\n",
        )

    def test_prints_none_when_both_lists_are_empty(self):
        output = io.StringIO()
        with redirect_stdout(output):
            cv_match.print_results([], [])

        self.assertIn("MATCHED REQUIREMENTS\n(none)", output.getvalue())
        self.assertIn("UNMATCHED REQUIREMENTS\n(none)", output.getvalue())


class RealCliTests(unittest.TestCase):
    def run_cli(self, stdin_text):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--cli"],
            input=stdin_text,
            text=True,
            capture_output=True,
            cwd=ROOT,
            check=False,
        )

    def test_real_stdin_reports_match_and_missing_requirement(self):
        result = self.run_cli(
            "=== CV ===\n"
            "  Experienced PYTHON developer  \n"
            "SQL\n"
            "=== JOB REQUIREMENTS ===\n"
            "python developer\n"
            "Docker\n"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("MATCHED REQUIREMENTS", result.stdout)
        self.assertIn("- python developer", result.stdout)
        self.assertIn(
            "Evidence (CV line 1): Experienced PYTHON developer",
            result.stdout,
        )
        self.assertIn("UNMATCHED REQUIREMENTS\n- Docker", result.stdout)

    def test_real_stdin_empty_cv_and_requirements_prints_none(self):
        result = self.run_cli(
            "=== CV ===\n"
            "  \n"
            "=== JOB REQUIREMENTS ===\n"
            "\t\n"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("MATCHED REQUIREMENTS\n(none)", result.stdout)
        self.assertIn("UNMATCHED REQUIREMENTS\n(none)", result.stdout)

    def test_real_stdin_does_not_infer_synonym_or_experience(self):
        result = self.run_cli(
            "=== CV ===\n"
            "ML\n"
            "Python\n"
            "=== JOB REQUIREMENTS ===\n"
            "Machine Learning\n"
            "5 years of Python\n"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "UNMATCHED REQUIREMENTS\n"
            "- Machine Learning\n"
            "- 5 years of Python",
            result.stdout,
        )

    def test_closed_non_tty_stdin_uses_terminal_and_requirement_end_marker(self):
        terminal_input = io.StringIO(
            "Python developer\n"
            "=== JOB REQUIREMENTS ===\n"
            "Python developer\n"
            "=== END REQUIREMENTS ===\n"
            "This line must not be read\n"
        )
        output = io.StringIO()
        errors = io.StringIO()

        with patch.object(cv_match.sys, "stdin", io.StringIO("")):
            with patch("builtins.open", return_value=terminal_input) as open_terminal:
                with redirect_stdout(output), redirect_stderr(errors):
                    cv_match.main()

        open_terminal.assert_called_once_with("/dev/tty", "r")
        self.assertIn("Enter one CV entry per line.", output.getvalue())
        self.assertIn(
            "enter === END REQUIREMENTS === to finish",
            output.getvalue(),
        )
        self.assertIn("MATCHED REQUIREMENTS\n- Python developer", output.getvalue())
        self.assertNotIn("This line must not be read", output.getvalue())
        self.assertEqual(errors.getvalue(), "")

    def test_nonempty_invalid_non_tty_stdin_falls_back_to_terminal(self):
        terminal_input = io.StringIO(
            "Python developer\n"
            "=== JOB REQUIREMENTS ===\n"
            "Python developer\n"
            "=== END REQUIREMENTS ===\n"
        )
        output = io.StringIO()

        with patch.object(
            cv_match.sys, "stdin", io.StringIO("launcher status: ready\n")
        ):
            with patch("builtins.open", return_value=terminal_input) as open_terminal:
                with redirect_stdout(output):
                    result = cv_match.main()

        open_terminal.assert_called_once_with("/dev/tty", "r")
        self.assertEqual(result, 0)
        self.assertIn("MATCHED REQUIREMENTS\n- Python developer", output.getvalue())

    def test_valid_non_tty_delimited_stdin_does_not_open_terminal(self):
        piped_input = (
            "=== CV ===\n"
            "Python developer\n"
            "=== JOB REQUIREMENTS ===\n"
            "Python\n"
            "=== END REQUIREMENTS ===\n"
            "ignore after end marker\n"
        )
        output = io.StringIO()

        with patch.object(cv_match.sys, "stdin", io.StringIO(piped_input)):
            with patch("builtins.open", side_effect=AssertionError("unexpected tty")):
                with redirect_stdout(output):
                    result = cv_match.main()

        self.assertEqual(result, 0)
        self.assertIn("MATCHED REQUIREMENTS\n- Python", output.getvalue())
        self.assertNotIn("ignore after end marker", output.getvalue())

    def test_missing_terminal_and_invalid_stdin_prints_guidance(self):
        errors = io.StringIO()
        output = io.StringIO()

        with patch.object(cv_match.sys, "stdin", io.StringIO("launcher data")):
            with patch("builtins.open", side_effect=OSError("no tty")):
                with redirect_stdout(output), redirect_stderr(errors):
                    result = cv_match.main()

        self.assertEqual(result, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("No interactive terminal is available", errors.getvalue())
        self.assertIn("=== CV ===", errors.getvalue())
        self.assertIn("=== JOB REQUIREMENTS ===", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
