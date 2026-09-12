import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import inimerge


class ParseIniTests(unittest.TestCase):
    def test_parses_sections_and_values(self):
        doc = inimerge.parse_ini('''[server]
port = 8080

[db]
name = app
''')
        self.assertEqual(doc.section_order, ['server', 'db'])
        self.assertEqual(doc.get_option('server', 'port'), '8080')
        self.assertEqual(doc.get_option('db', 'name'), 'app')

    def test_ignores_comments_and_blank_lines(self):
        doc = inimerge.parse_ini('''# comment

; another
[app]
key = value
''')
        self.assertEqual(doc.get_option('app', 'key'), 'value')

    def test_duplicate_key_last_wins(self):
        doc = inimerge.parse_ini('''[app]
key = first
key = second
''')
        self.assertEqual(doc.get_option('app', 'key'), 'second')

    def test_rejects_key_before_section(self):
        with self.assertRaises(inimerge.IniMergeError) as ctx:
            inimerge.parse_ini('key = value' + chr(10), source='bad.ini')
        self.assertIn('bad.ini:1', str(ctx.exception))

    def test_rejects_empty_section(self):
        with self.assertRaises(inimerge.IniMergeError):
            inimerge.parse_ini('[]' + chr(10))

    def test_rejects_missing_equals(self):
        with self.assertRaises(inimerge.IniMergeError):
            inimerge.parse_ini('''[app]
key
''')


class MergeTests(unittest.TestCase):
    def test_later_file_overrides_earlier(self):
        base = inimerge.parse_ini('''[server]
port = 8080
host = local
''')
        local = inimerge.parse_ini('''[server]
port = 9000
''')
        result = inimerge.merge_documents([base, local])
        self.assertEqual(result.document.get_option('server', 'port'), '9000')
        self.assertEqual(result.document.get_option('server', 'host'), 'local')

    def test_keeps_first_seen_section_order(self):
        base = inimerge.parse_ini('''[one]
a = 1
''')
        local = inimerge.parse_ini('''[two]
b = 2
[one]
c = 3
''')
        result = inimerge.merge_documents([base, local])
        self.assertEqual(result.document.section_order, ['one', 'two'])

    def test_tracks_overrides(self):
        base = inimerge.parse_ini('''[app]
key = old
''')
        local = inimerge.parse_ini('''[app]
key = new
''')
        result = inimerge.merge_documents([base, local])
        self.assertEqual(len(result.overrides), 1)
        self.assertEqual(result.overrides[0].value, 'new')

    def test_render_document(self):
        doc = inimerge.parse_ini('''[app]
key = value
[db]
name = app
''')
        text = inimerge.render_document(doc)
        self.assertIn('[app]' + chr(10) + 'key = value', text)
        self.assertTrue(text.endswith(chr(10)))

    def test_empty_input_list_is_rejected(self):
        with self.assertRaises(inimerge.IniMergeError):
            inimerge.merge_documents([])


class CliTests(unittest.TestCase):
    def test_writes_merged_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / 'base.ini'
            local = root / 'local.ini'
            out = root / 'merged.ini'
            base.write_text('[server]' + chr(10) + 'port = 8080' + chr(10), encoding='utf-8')
            local.write_text('[server]' + chr(10) + 'port = 9000' + chr(10), encoding='utf-8')
            code = inimerge.main([str(base), str(local), '--out', str(out)])
            self.assertEqual(code, 0)
            self.assertIn('port = 9000', out.read_text(encoding='utf-8'))

    def test_missing_file_exits_two(self):
        with self.assertRaises(SystemExit) as ctx:
            inimerge.main(['/no/such/file.ini'])
        self.assertEqual(ctx.exception.code, 2)

    def test_verbose_reports_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / 'base.ini'
            local = root / 'local.ini'
            out = root / 'merged.ini'
            base.write_text('[app]' + chr(10) + 'key = old' + chr(10), encoding='utf-8')
            local.write_text('[app]' + chr(10) + 'key = new' + chr(10), encoding='utf-8')
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = inimerge.main([str(base), str(local), '--out', str(out), '--verbose'])
            self.assertEqual(code, 0)
            self.assertIn('override [app] key = new', stderr.getvalue())


if __name__ == '__main__':
    unittest.main()
