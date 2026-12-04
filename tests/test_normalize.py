import unittest
from app import normalize
class Normalize(unittest.TestCase):
    def test_link(self):
        rows=normalize({"lines":[{"id":"L","shortName":"N","mode":"Train"}],"impactedObjects":[{"id":"L","type":"line","disruptionIds":["D"]}],"disruptions":[{"id":"D","title":"Test","severity":"BLOQUANTE"}]})
        self.assertEqual(rows[0]["lines"][0]["name"],"N")
    def test_empty(self):
        self.assertEqual(normalize({"lines":[],"impactedObjects":[],"disruptions":[]}),[])
    def test_invalid(self):
        with self.assertRaises(ValueError): normalize({"error":"bad"})
if __name__=="__main__": unittest.main()
