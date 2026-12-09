"""Real ASGI route contract tests; HTTPX ASGITransport avoids loopback sockets."""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from backend.main import app
from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.semiglobal import CandidateLimitExceeded
from tests.asgi_client import SyncASGIClient

ROOT=Path(__file__).resolve().parents[1]


class MappingApiVersionRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=SyncASGIClient(app)
        adapter=DataAdapter(ROOT)
        chain=next(c for c in adapter.load_structures()["7S4U"].chains if c.biological_role=="TS")
        sequence=chain.sequence_5_to_3
        cls.v11={"sequence_raw":sequence,"molecule_type":"DNA","sequence_orientation":"5_to_3","role":"TS","pdb_id":"7S4U","label_asym_id":chain.label_asym_id,"alignment_method":"exact","reverse_complement":False}
        cls.v12={**cls.v11,"schema_version":"1.2","request_id":"route-v12-valid"}

    def test_unversioned_valid_and_invalid_requests_remain_v11(self):
        valid=self.client.post("/api/mappings/sequence",json=self.v11)
        self.assertEqual(valid.status_code,200,valid.text)
        self.assertEqual(valid.json()["schema_version"],"1.1")
        self.assertEqual(valid.json()["viewer_selection_policy"],"automatic_exact_unique")
        self.assertEqual(valid.json()["alignment_candidates"][0]["viewer_selection_policy"],"automatic_exact_unique")
        invalid={k:v for k,v in self.v11.items() if k!="molecule_type"}
        response=self.client.post("/api/mappings/sequence",json=invalid)
        self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(response.json()["schema_version"],"1.1")
        self.assertEqual(response.json()["error_code"],"invalid_input")

    def test_explicit_v11_valid_and_invalid_requests_remain_v11(self):
        valid=self.client.post("/api/mappings/sequence",json={**self.v11,"schema_version":"1.1"})
        self.assertEqual(valid.status_code,200,valid.text)
        self.assertEqual(valid.json()["schema_version"],"1.1")
        invalid={**self.v11,"schema_version":"1.1"}; invalid.pop("molecule_type")
        response=self.client.post("/api/mappings/sequence",json=invalid)
        self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(response.json()["schema_version"],"1.1")
        self.assertEqual(response.json()["error_code"],"invalid_input")

    def test_explicit_v12_valid_and_invalid_requests_remain_v12(self):
        valid=self.client.post("/api/mappings/sequence",json=self.v12)
        self.assertEqual(valid.status_code,200,valid.text)
        self.assertEqual(valid.json()["schema_version"],"1.2")
        invalid={**self.v12}; invalid.pop("molecule_type")
        response=self.client.post("/api/mappings/sequence",json=invalid)
        self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(response.json()["schema_version"],"1.2")
        self.assertEqual(response.json()["error_code"],"invalid_input")

    def test_unsupported_version_and_overflow_have_distinct_v12_errors(self):
        unsupported=self.client.post("/api/mappings/sequence",json={**self.v11,"schema_version":"9.9"})
        self.assertEqual(unsupported.status_code,422)
        self.assertEqual(unsupported.json()["schema_version"],"1.2")
        self.assertEqual(unsupported.json()["error_code"],"unsupported_version")
        self.assertEqual(unsupported.json()["details"]["supported_versions"],["1.1","1.2"])

        with patch("backend.main._mapping_from_sequence_v12",side_effect=CandidateLimitExceeded(10_001)):
            overflow=self.client.post("/api/mappings/sequence",json=self.v12)
        self.assertEqual(overflow.status_code,422)
        body=overflow.json()
        self.assertEqual((body["schema_version"],body["error_code"]),("1.2","candidate_limit_exceeded"))
        self.assertTrue(body["details"]["overflow"])
        self.assertFalse(body["details"]["returned_candidates_complete"])
        self.assertEqual(body["details"]["mapping_status"],"not_assessed")


if __name__=="__main__":
    unittest.main()
