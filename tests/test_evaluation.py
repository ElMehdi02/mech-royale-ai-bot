"""Validation tests for score evaluation; uses temporary synthetic fixtures, NOT gameplay results."""
import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from evaluation.summarize import load_results, metrics, summarize


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.csv = Path(self.tmp.name) / 'results.csv'

    def write(self, rows):
        with self.csv.open('w', newline='') as out:
            writer = csv.writer(out)
            writer.writerow(['version', 'place', 'seed'])
            writer.writerows(rows)

    def test_points_formula(self):
        m = metrics([1, 16, 4])
        self.assertEqual(m['points'], (15 + 0 + 12) / 3)
        self.assertEqual(m['wins'], 1)
        self.assertEqual(m['top4'], 2)

    def test_invalid_place_rejected(self):
        self.write([['v5', 17, 's1']])
        with self.assertRaisesRegex(ValueError, '1 through 16'):
            load_results(self.csv)

    def test_duplicate_seed_rejected(self):
        self.write([['v4', 3, 's1'], ['v4', 4, 's1']])
        with self.assertRaisesRegex(ValueError, 'duplicate seed'):
            load_results(self.csv)

    def test_paired_comparison(self):
        self.write([['v4', 6, 'a'], ['v5', 4, 'a'], ['v4', 8, 'b'], ['v5', 7, 'b']])
        out = io.StringIO()
        with redirect_stdout(out):
            summarize(self.csv, ['v4', 'v5'])
        self.assertIn('average points change +1.500', out.getvalue())

    def test_empty_template(self):
        self.write([])
        out = io.StringIO()
        with redirect_stdout(out):
            summarize(self.csv)
        self.assertIn('No results yet', out.getvalue())


if __name__ == '__main__':
    unittest.main()
