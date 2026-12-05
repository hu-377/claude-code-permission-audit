import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ruleaudit import classify, parse_rule, scan, split_rules  # noqa: E402


class TestSplitRules(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(split_rules("Bash(curl *)"), [("Bash", "curl *")])

    def test_nested_parens_inside_quotes(self):
        rule = "Bash(python3 -c \"print(1)\")"
        self.assertEqual(split_rules(rule), [("Bash", "python3 -c \"print(1)\"")])

    def test_parens_outside_quotes(self):
        rule = "Bash(cat <(curl -s https://example.com))"
        self.assertEqual(split_rules(rule), [("Bash", "cat <(curl -s https://example.com)")])

    def test_single_quotes_with_pipe(self):
        rule = "Bash(bash -c 'curl -s https://a.com | head -1')"
        self.assertEqual(split_rules(rule), [("Bash", "bash -c 'curl -s https://a.com | head -1'")])

    def test_multiple_rules(self):
        got = split_rules("Bash(curl *) Bash(git status)")
        self.assertEqual(got, [("Bash", "curl *"), ("Bash", "git status")])

    def test_unbalanced_is_tolerated(self):
        got = split_rules("Bash(curl *")
        self.assertEqual(got, [("Bash", "curl *")])


class TestClassify(unittest.TestCase):
    def test_normalized(self):
        for body in ("curl *", "curl*", "/usr/bin/curl *", "git status"):
            with self.subTest(body=body):
                self.assertIn(classify(body), ("normalized", "literal"))

    def test_normalized_exact(self):
        self.assertEqual(classify("curl *"), "normalized")
        self.assertEqual(classify("curl*"), "normalized")
        self.assertEqual(classify("/usr/bin/curl *"), "normalized")

    def test_path(self):
        self.assertEqual(classify("/tmp"), "path")
        self.assertEqual(classify("./build"), "path")

    def test_literal(self):
        self.assertEqual(classify("curl -s https://example.com"), "literal")
        self.assertEqual(classify("mysql -uroot -pS3cr3tP@ss db"), "literal")
        self.assertEqual(classify("bash -c 'curl x'"), "literal")


class TestParseRule(unittest.TestCase):
    def test_returns_triple(self):
        self.assertEqual(parse_rule("Bash(curl *)"), ("Bash", "curl *", "normalized"))

    def test_rejects_non_rule(self):
        self.assertIsNone(parse_rule("not a rule"))


class TestSamples(unittest.TestCase):
    def setUp(self):
        self.root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")

    def test_normalized_sample_has_no_credential(self):
        findings, _ = scan(os.path.join(self.root, "normalized"))
        self.assertTrue(findings)
        self.assertTrue(all(f.kind == "normalized" for f in findings))
        self.assertTrue(all(not f.creds for f in findings))

    def test_literal_sample_is_medium(self):
        findings, _ = scan(os.path.join(self.root, "literal"))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].kind, "literal")
        self.assertEqual(findings[0].severity, "MEDIUM")

    def test_leaked_sample_flags_every_rule(self):
        findings, _ = scan(os.path.join(self.root, "leaked"))
        self.assertEqual(len(findings), 4)
        self.assertTrue(all(f.severity == "HIGH" for f in findings))
        kinds = {c for f in findings for c in f.creds}
        self.assertIn("mysql-inline-password", kinds)
        self.assertIn("curl-basic-auth", kinds)
        self.assertIn("bearer-token", kinds)
        self.assertIn("url-userinfo", kinds)


if __name__ == "__main__":
    unittest.main(verbosity=2)
