import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from navigation import GridNavigator

class NavigationTests(unittest.TestCase):
    def setUp(self):
        # Rectangle obstacle across a direct route.
        self.nav = GridNavigator(lambda x, y, z: 15 <= x <= 45 and -12 <= y <= 12,
                                 step=6, max_expansions=500)

    def test_open_path(self):
        self.assertTrue(self.nav.line_open((0, 30), (60, 30), 0))

    def test_obstructed_path(self):
        self.assertFalse(self.nav.line_open((0, 0), (60, 0), 0))

    def test_routes_around_obstacle(self):
        route = self.nav.route((0, 0), (60, 0), 0)
        self.assertTrue(route, 'A* should find an escape route')
        self.assertTrue(any(abs(y) > 14 for x, y in route))
        self.assertEqual(route[-1], (60, 0))

    def test_unreachable_bounded(self):
        nav = GridNavigator(lambda x, y, z: x > 12, step=6, max_expansions=80)
        self.assertEqual(nav.route((0, 0), (100, 0), 0), [])

if __name__ == '__main__':
    unittest.main()
