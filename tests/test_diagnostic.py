import json
import unittest
from app import diagnostic_sample, diagnostic_report

class DiagnosticTests(unittest.TestCase):
    def test_sample(self):
        data={"disruptions":[{"id":"D1","message":"test"},{"id":"D2"},{"id":"D3"}],"apiKey":"secret-value"}
        sample=diagnostic_sample(data)
        self.assertEqual(len(sample["disruptions"]),2)
        self.assertEqual(sample["apiKey"],"[masqué]")
        report=diagnostic_report(data,200,"application/json",100,"secret-value")
        self.assertNotIn("secret-value",report)
        self.assertEqual(json.loads(report)["http"],200)
    def test_root_list(self):
        report=json.loads(diagnostic_report([{"fields":{"x":1}}],200,"application/json",20,""))
        self.assertEqual(report["root_type"],"list")
        self.assertIn("fields",report["sample"])
