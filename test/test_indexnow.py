import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import indexnow


class IndexNowTests(unittest.TestCase):
    def test_selects_added_changed_and_deleted_canonicals(self):
        home = indexnow.ORIGIN + '/'
        before = {home, home + 'old/', home + 'unchanged/'}
        after = {home, home + 'new/', home + 'unchanged/'}
        paths = ['index.html', 'old/index.html', 'new/index.html', 'en/index.html', 'assets/styles.css']
        self.assertEqual(indexnow.changed_urls(before, after, paths), {home, home + 'old/', home + 'new/'})

    def test_rejects_external_sitemap_entry(self):
        with self.assertRaises(ValueError):
            indexnow.sitemap('<urlset><url><loc>https://example.org/</loc></url></urlset>')

    @patch.object(sys, 'argv', ['indexnow.py', '--full'])
    @patch('urllib.request.urlopen')
    def test_wrong_published_key_prevents_submission(self, open_url):
        response = MagicMock()
        response.geturl.return_value = f'{indexnow.ORIGIN}/{indexnow.KEY_FILE}'
        response.read.return_value = b'wrong'
        open_url.return_value.__enter__.return_value = response
        with self.assertRaisesRegex(ValueError, 'Published key'):
            indexnow.main()
        open_url.assert_called_once()
