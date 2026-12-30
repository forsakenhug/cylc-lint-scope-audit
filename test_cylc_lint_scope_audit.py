import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from cylc_lint_scope_audit import audit, scopes

FIXTURE = '[runtime]\n    [[sync]]\n        script = """\n            rsync \\\n                --times \\\n                example\n        """\n        [[[directives]]]\n            --time = 15\n        [[[environment]]]\n            --times = value\n'


class ScopeTests(unittest.TestCase):
    def test_script_and_directive(self):
        self.assertEqual(audit(FIXTURE,[5,9,11]), [
            {"line":5,"scope":"multiline_runtime_script"},
            {"line":9,"scope":"runtime_directives"},
            {"line":11,"scope":"unknown"}
        ])

    def test_sections_inside_script_are_not_headers(self):
        text='[runtime]\n[[task]]\nscript = """\n[[[directives]]]\n--time\n"""\n--time\n'
        self.assertEqual(audit(text,[4,5,7]),[
            {"line":4,"scope":"multiline_runtime_script"},
            {"line":5,"scope":"multiline_runtime_script"},
            {"line":7,"scope":"unknown"}])

    def test_single_quotes(self):
        text="[runtime]\n[[task]]\npre-script = '''\n--time\n'''\n"
        self.assertEqual(audit(text,[4]),[{"line":4,"scope":"multiline_runtime_script"}])

    def test_other_multiline_value(self):
        text='[runtime]\n[[task]]\nmeta = """\n--times\n"""\n'
        self.assertEqual(audit(text,[4]),[{"line":4,"scope":"other_multiline_value"}])

    def test_inline_triple_does_not_open_block(self):
        text='[runtime]\n[[task]]\nscript = """echo ok"""\n[[[directives]]]\n--time\n'
        self.assertEqual(audit(text,[5]),[{"line":5,"scope":"runtime_directives"}])

    def test_new_task_resets_directives(self):
        text='[runtime]\n[[a]]\n[[[directives]]]\n--time\n[[b]]\n--time\n'
        self.assertEqual([row["scope"] for row in audit(text,[4,6])],["runtime_directives","unknown"])

    def test_wrong_root(self):
        text='[other]\n[[task]]\nscript = """\n--time\n"""\n'
        self.assertEqual(audit(text,[4]),[{"line":4,"scope":"other_multiline_value"}])

    def test_headers_with_comments(self):
        text='[runtime] # okay\n[[task]] # okay\n[[[directives]]] # okay\n--time\n'
        self.assertEqual(audit(text,[4]),[{"line":4,"scope":"runtime_directives"}])

    def test_malformed_header_invalidates_scope(self):
        text='[runtime]\n[[task]]\n[[[directives]]]\n[broken\n--time\n'
        self.assertEqual(audit(text,[5]),[{"line":5,"scope":"unknown"}])

    def test_unclosed_multiline_refused(self):
        with self.assertRaises(ValueError):
            scopes('[runtime]\n[[task]]\nscript = """\n--times\n')

    def test_empty_or_out_of_range(self):
        for value in (0,-1,12,True):
            with self.assertRaises(ValueError):
                audit(FIXTURE,[value])

    def test_templating_and_includes_do_not_guess(self):
        for marker in ('#!Jinja2','%include other.cylc','{{ macro }}','{% set x = 1 %}','{# comment #}'):
            with self.subTest(marker=marker):
                self.assertEqual(audit(marker+"\n"+FIXTURE,[6]),[{"line":6,"scope":"template_or_include"}])

    def test_outside_script_continuation_is_unknown(self):
        text='[runtime]\n[[task]]\nfoo = x \\\n[[[directives]]]\n--time\n'
        self.assertEqual(audit(text,[5]),[{"line":5,"scope":"unknown_continuation"}])

    def test_unicode_separator_does_not_shift_line_numbers(self):
        text=FIXTURE.replace("example","Example\u2028text")
        self.assertEqual(audit(text,[5,9]),audit(FIXTURE,[5,9]))

    def test_crlf_positions(self):
        self.assertEqual(audit(FIXTURE.replace("\n","\r\n"),[5,9]),audit(FIXTURE,[5,9]))

    def test_cli_bom_and_no_content_leak(self):
        script=pathlib.Path(__file__).with_name("cylc_lint_scope_audit.py")
        with tempfile.TemporaryDirectory() as directory:
            source=pathlib.Path(directory)/"flow.cylc"
            raw=("\ufeff"+FIXTURE.replace("example","PRIVATE")).encode()
            source.write_bytes(raw)
            result=subprocess.run([sys.executable,str(script),str(source),"5","9"],capture_output=True,text=True)
            self.assertEqual(result.returncode,0)
            self.assertNotIn("PRIVATE",result.stdout+result.stderr)
            self.assertEqual(json.loads(result.stdout),audit(FIXTURE,[5,9]))
            self.assertEqual(source.read_bytes(),raw)
            self.assertEqual(subprocess.run([sys.executable,str(script),str(source),"500"],capture_output=True).returncode,2)


if __name__=="__main__":
    unittest.main()
