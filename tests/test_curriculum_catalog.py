import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from curriculum_catalog import (
    build_auto_tag_prompt,
    build_difficulty_reclassify_prompt,
    normalize_curriculum_tags,
    normalize_difficulty,
)


class TestCurriculumCatalog(unittest.TestCase):
    def test_normalize_snaps_to_official_catalog_and_keeps_specific_kelas(self):
        tags = normalize_curriculum_tags(
            subject_name="IPAS",
            materi="makhluk hidup",
            sub_materi="ekosistem & rantai makanan",
            fase="Fase C",
            kelas="6",
        )
        self.assertEqual(tags["materi"], "Makhluk Hidup dan Lingkungannya")
        self.assertEqual(tags["sub_materi"], "Ekosistem & Rantai Makanan")
        self.assertEqual(tags["fase"], "Fase C")
        self.assertEqual(tags["kelas"], "Kelas 6")

    def test_normalize_derives_fase_from_kelas_for_non_catalog_subject(self):
        tags = normalize_curriculum_tags(
            subject_name="PPKn",
            materi="Nilai Pancasila",
            sub_materi="Gotong Royong",
            fase=None,
            kelas="Kelas 4",
        )
        self.assertEqual(tags["materi"], "Nilai Pancasila")
        self.assertEqual(tags["sub_materi"], "Gotong Royong")
        self.assertEqual(tags["fase"], "Fase B")
        self.assertEqual(tags["kelas"], "Kelas 4")

    def test_build_auto_tag_prompt_contains_question_and_catalog(self):
        prompt = build_auto_tag_prompt(
            [
                {
                    "id": 42,
                    "subject_name": "Matematika",
                    "question_text": "Hitunglah hasil dari 3/4 + 0,25.",
                }
            ]
        )
        self.assertIn("Elemen Bilangan", prompt)
        self.assertIn('"question_id": 42', prompt)
        self.assertIn("Operasi Pecahan & Desimal", prompt)
        self.assertIn('"difficulty"', prompt)

    def test_normalize_difficulty_accepts_english_and_indonesian_aliases(self):
        self.assertEqual(normalize_difficulty("easy"), "EASY")
        self.assertEqual(normalize_difficulty("Mudah"), "EASY")
        self.assertEqual(normalize_difficulty("SEDANG"), "MEDIUM")
        self.assertEqual(normalize_difficulty("sulit"), "HARD")
        self.assertIsNone(normalize_difficulty("unknown"))

    def test_build_difficulty_reclassify_prompt_includes_kelas_and_rubric(self):
        prompt = build_difficulty_reclassify_prompt(
            [
                {
                    "id": 7,
                    "subject_name": "Matematika",
                    "kelas": "Kelas 5",
                    "fase": "Fase C",
                    "question_text": "Hitung luas gabungan dua bangun datar.",
                }
            ]
        )
        self.assertIn('"question_id": 7', prompt)
        self.assertIn('"kelas": "Kelas 5"', prompt)
        self.assertIn('"difficulty"', prompt)


if __name__ == "__main__":
    unittest.main()
