import unittest
from pathlib import Path

from fastapi import HTTPException

from backend.main import (
    ALLOWED_PDB_IDS,
    PROJECT_ROOT,
    OligoMappingRequest,
    SequenceMappingRequest,
    _pdb_id,
    mapping_from_oligo,
    _mapping_from_sequence_v11,
    app,
    structure_cif,
    structure_metadata,
    structures,
)
from cas9scope_mapping.adapter import sha256
from tests.asgi_client import SyncASGIClient


class StructureApiTests(unittest.TestCase):
    def test_original_cif_download_remains_uncompressed_and_byte_identical(self):
        response = SyncASGIClient(app).get("/api/structures/7S4X/cif", headers={"accept-encoding": "gzip"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.headers.get("content-encoding"))
        self.assertEqual(response.content, (PROJECT_ROOT / "data" / "structures" / "7S4X.cif").read_bytes())

    def test_large_structure_inventory_is_gzipped_without_changing_json(self):
        response = SyncASGIClient(app).get("/api/structures", headers={"accept-encoding": "gzip"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("content-encoding"), "gzip")
        self.assertLess(int(response.headers["content-length"]), 200_000)
        self.assertEqual(response.json(), structures())

    def test_cif_endpoint_serves_each_original_local_mmcif(self):
        for pdb_id in sorted(ALLOWED_PDB_IDS):
            response = structure_cif(pdb_id)
            path = Path(response.path)
            self.assertEqual(path, PROJECT_ROOT / "data" / "structures" / f"{pdb_id}.cif")
            with path.open(encoding="utf-8") as source:
                self.assertIn("data_", source.read(300))
            self.assertEqual(response.media_type, "chemical/x-mmcif")

    def test_path_and_unknown_id_are_rejected(self):
        for pdb_id in ("../README", "9999", "7S4U.cif"):
            with self.assertRaises(HTTPException):
                _pdb_id(pdb_id)

    def test_metadata_hash_matches_unmodified_structure_file(self):
        for pdb_id in sorted(ALLOWED_PDB_IDS):
            metadata = structure_metadata(pdb_id)
            cif_path = PROJECT_ROOT / "data" / "structures" / f"{pdb_id}.cif"
            self.assertEqual(metadata["pdb_id"], pdb_id)
            self.assertEqual(len(metadata["mmcif_sha256"]), 64)
            self.assertEqual(metadata["mmcif_sha256"], sha256(cif_path))

    def test_7s4x_experimental_ts_remains_two_independent_molstar_chains(self):
        result = mapping_from_oligo(OligoMappingRequest(pdb_id="7S4X", oligo_id="Bravo2022_18-20MM_TS"))
        segments = result["segments"]
        self.assertEqual({segment["label_asym_id"] for segment in segments}, {"C", "D"})
        self.assertEqual({segment["auth_asym_id"] for segment in segments}, {"C", "c"})
        self.assertEqual(result["physical_chain_merge"], False)
        self.assertTrue(all(item["coordinate_presence"] for segment in segments for item in segment["viewer_selections"]))

    def test_inventory_keeps_5f9r_gtp_and_both_numbering_systems(self):
        data = structures()
        chain = next(chain for item in data["structures"] if item["pdb_id"] == "5F9R" for chain in item["chains"] if chain["label_asym_id"] == "B")
        first = chain["residues"][0]
        self.assertEqual((chain["label_asym_id"], chain["auth_asym_id"]), ("B", "A"))
        self.assertEqual(first["component_id"], "GTP")
        self.assertEqual(first["coordinate_status"], "observed")
        self.assertEqual(first["component_kind"], "special_component")
        self.assertTrue(first["coordinate_presence"])
        self.assertEqual([item["coordinate_presence"] for item in chain["residues"][-2:]], [False, False])

    def test_5f9r_gtp_component_is_not_lost_in_mapping_response(self):
        result = _mapping_from_sequence_v11(SequenceMappingRequest(
            pdb_id="5F9R", sequence="GGCGCAUAAAGA", molecule_type="RNA", role="gRNA", label_asym_id="B",
            allow_reverse_complement=False, method="exact",
        ))
        selections = [item for candidate in result["candidates"] for item in candidate["viewer_selections"]]
        self.assertTrue(any(item["component_id"] == "GTP" and item["component_kind"] == "special_component" and item["coordinate_status"] == "observed" for item in selections))


if __name__ == "__main__":
    unittest.main()
