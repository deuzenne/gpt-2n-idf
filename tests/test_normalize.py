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
    def test_v2_nested_multiple_lines_and_stops(self):
        data = {
            "disruptions": [
                {"id":"D1","title":"Bus : Travaux","message":"<p>Déviation</p>",
                 "severity":"BLOQUANTE","applicationPeriods":[{"begin":"20261207T070000","end":"20261209T190000"}]},
                {"id":"D2","shortMessage":"Arrêt non desservi"},
                {"id":"D3","title":"Sans association"}
            ],
            "lines": [
                {"id":"L1","shortName":"245","mode":"Bus","networkId":"N1",
                 "impactedObjects":[
                     {"id":"L1","type":"line","name":"245","disruptionIds":["D1","D1"]},
                     {"id":"S1","type":"stop_point","name":"Sangle","disruptionIds":["D1","D2"]}]},
                {"id":"L2","name":"220","mode":"Bus",
                 "impactedObjects":[{"id":"S1","type":"stop_point","name":"Sangle","disruptionIds":["D1"]}]},
                {"id":"L3","name":"7820","mode":"Bus","impactedObjects":[]}
            ],
            "lastUpdatedDate":"2026-12-04T22:45:14.660Z"
        }
        rows = {r["id"]: r for r in normalize(data)}
        self.assertEqual([l["id"] for l in rows["D1"]["lines"]], ["L1","L2"])
        self.assertEqual(len(rows["D1"]["objects"]), 2)
        self.assertEqual(rows["D1"]["lines"][0]["networkId"], "N1")
        self.assertEqual(rows["D1"]["periods"][0]["begin"], "20261207T070000")
        self.assertEqual([l["id"] for l in rows["D2"]["lines"]], ["L1"])
        self.assertEqual(rows["D2"]["message"], "Arrêt non desservi")
        self.assertEqual(rows["D3"]["lines"], [])
    def test_v2_empty(self):
        self.assertEqual(normalize({"lines":[],"disruptions":[]}), [])
    def test_v2_invalid_links(self):
        with self.assertRaises(ValueError):
            normalize({"disruptions":[{"id":"D"}],"lines":[{"id":"L","impactedObjects":[{"id":"S","disruptionIds":"D"}]}]})
    def test_v2_missing_mapping(self):
        with self.assertRaises(ValueError):
            normalize({"disruptions":[{"id":"D"}],"lines":[{"id":"L"}]})
if __name__=="__main__": unittest.main()
