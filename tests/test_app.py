import runpy
import sys
import types
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import cv_match


ROOT = Path(__file__).resolve().parents[1]


class FakeColumn:
    def __init__(self, streamlit):
        self.streamlit = streamlit

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def subheader(self, text):
        self.streamlit.subheaders.append(text)

    def write(self, text):
        self.streamlit.writes.append(text)

    def caption(self, text):
        self.streamlit.captions.append(text)

    def text(self, text):
        self.streamlit.texts.append(text)


class FakeStreamlit(types.ModuleType):
    def __init__(self):
        super().__init__("streamlit")
        self.warnings = []
        self.infos = []
        self.subheaders = []
        self.writes = []
        self.captions = []
        self.texts = []
        self.inputs = {
            "Currículum vitae (CV)": "Python developer",
            "Requisitos del puesto": "Python\nDocker",
        }

    def set_page_config(self, **_):
        pass

    def title(self, *_):
        pass

    def write(self, text):
        self.writes.append(text)

    def subheader(self, text):
        self.subheaders.append(text)

    def caption(self, text):
        self.captions.append(text)

    def text(self, text):
        self.texts.append(text)

    def form(self, *_):
        return nullcontext()

    def text_area(self, label, **_):
        return self.inputs[label]

    def form_submit_button(self, *_):
        return True

    def info(self, message):
        self.infos.append(message)

    def warning(self, message):
        self.warnings.append(message)

    def columns(self, count):
        return [FakeColumn(self) for _ in range(count)]


class StreamlitIntegrationTests(unittest.TestCase):
    def test_submit_uses_semantic_comparison_and_surfaces_failure_warning(self):
        fake_streamlit = FakeStreamlit()
        matched = [("Python", 1, "Python developer")]
        unmatched = ["Docker"]
        warning = "Ollama no está disponible; solo coincidencias deterministas."

        with patch.dict(sys.modules, {"streamlit": fake_streamlit}):
            with patch.object(
                cv_match,
                "compare_text_with_semantics",
                return_value=(matched, unmatched, warning),
            ) as compare:
                runpy.run_path(str(ROOT / "app.py"))

        compare.assert_called_once_with("Python developer", "Python\nDocker")
        self.assertEqual(len(fake_streamlit.infos), 1)
        self.assertIn("encontrados: 1; sin coincidencia: 1", fake_streamlit.infos[0])
        self.assertEqual(fake_streamlit.warnings, [warning])
        self.assertEqual(
            fake_streamlit.subheaders,
            ["Requisitos con evidencia", "Requisitos sin coincidencia"],
        )
        self.assertIn("Python developer", fake_streamlit.texts)
        self.assertIn("• Docker", fake_streamlit.writes)


if __name__ == "__main__":
    unittest.main()
