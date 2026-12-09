from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION, __version__


class DataIntegrityError(ValueError):
    """Raised when source artifacts contradict their recorded integrity metadata."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class Residue:
    pdb_id: str
    label_asym_id: str
    auth_asym_id: str
    entity_id: str
    label_seq_id: str
    auth_seq_id: str | None
    insertion_code: str | None
    mon_id: str
    auth_mon_id: str | None
    canonical: str | None
    component_id: str
    atom_count_by_model: dict[str, int]
    coordinate_status: str
    coordinate_presence: bool
    chemical_component_class: str = "unknown"


@dataclass
class Chain:
    pdb_id: str
    label_asym_id: str
    auth_asym_id: str
    entity_id: str
    polymer_type: str
    biological_role: str
    logical_strand_id: str | None
    segment_id: str | None
    sequence_raw: str
    sequence_normalized: str
    sequence_5_to_3: str | None
    sequence_orientation: dict[str, Any]
    sequence_length: int
    coordinate_residue_count: int
    coordinate_coverage: float
    role_evidence: list[dict[str, Any]]
    confidence: str
    residues: list[Residue] = field(default_factory=list)
    source_references: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Structure:
    pdb_id: str
    title: str
    experimental_method: list[str]
    resolution_angstrom: float | None
    source_url: str
    file_hash: str
    model_count: int
    model_ids: list[str]
    chains: list[Chain]
    source_references: list[dict[str, Any]]
    verification_status: str
    provenance: dict[str, Any]


@dataclass
class ExperimentalOligo:
    oligo_id: str
    condition: str
    strand_role: str
    raw_sequence: str | None
    normalized_sequence: str | None
    sequence_length: int | None
    sequence_direction: str
    source_reference: dict[str, Any]
    source_location: str
    verification_status: str
    completeness: str
    notes: list[str]
    sequence_kind: str = "experimental_oligo"
    normalization_steps: list[str] = field(default_factory=list)
    paper_mismatch_positions: str | None = None
    sequence_orientation_status: str = "not_assessed"
    molecule_type: str | None = None
    molecule_type_status: str = "unknown"
    molecule_type_evidence: dict[str, Any] | None = None


class DataAdapter:
    """Read-only, versioned adapter over phase 1-3 artifacts."""
    adapter_version = "1.0.0"

    def __init__(self, project_root: str | Path):
        self.root = Path(project_root).resolve()
        self._structures: dict[str, Structure] = {}
        self._oligos: list[ExperimentalOligo] | None = None
        self._oligo_residue_map: list[dict[str, Any]] | None = None
        self._provenance: dict[str, str] = {}

    def _json(self, rel: str):
        path = self.root / rel
        self._provenance[rel] = sha256(path)
        return json.loads(path.read_text(encoding="utf-8"))

    def _csv(self, rel: str):
        path = self.root / rel
        self._provenance[rel] = sha256(path)
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    @staticmethod
    def _nullable(value):
        if value in (None, "", ".", "?"):
            return None
        return str(value)

    @staticmethod
    def _normalize_polymer_sequence(sequence: str) -> str:
        """Normalize formatting only; never change molecule-specific symbols."""
        return "".join(sequence.split()).upper()

    @staticmethod
    def _normalize_oligo_sequence(sequence: str) -> tuple[str, list[str]]:
        """Apply only the formatting/modification-label operations represented by the source table."""
        value = sequence
        steps: list[str] = []
        if value.startswith("/") and value.count("/") >= 2:
            _, label, remainder = value.split("/", 2)
            value = remainder
            steps.append(f"remove_leading_modification_label:{label}")
        compact = "".join(value.split())
        if compact != value:
            steps.append("remove_whitespace")
        upper = compact.upper()
        if upper != compact:
            steps.append("uppercase")
        return upper, steps

    def load_structures(self) -> dict[str, Structure]:
        if self._structures:
            return self._structures
        roles = self._json("data/manifests/chain_role_manifest.json")
        all_rows = self._csv("data/reports/residue_coordinate_inventory.csv")
        by_chain: dict[tuple[str, str], list[dict]] = {}
        for row in all_rows:
            by_chain.setdefault((row["pdb_id"], row["label_asym_id"]), []).append(row)
        for rows in by_chain.values():
            rows.sort(key=lambda r: int(r["label_seq_id"]))
        for entry in roles["structures"]:
            pid = entry["pdb_id"]
            meta = self._json(f"data/structures/{pid}.metadata.json")
            cif_path = self.root / "data/structures" / f"{pid}.cif"
            cif_hash = sha256(cif_path)
            if meta.get("mmcif_sha256") != cif_hash:
                raise DataIntegrityError(f"{pid}: CIF hash does not match metadata")
            source_refs = [{"source_id":"rcsb_entry","title":f"RCSB PDB {pid}","url":meta["source_url"],"source_type":"database_entry","accessed_at":meta.get("retrieved_at_utc"),"location":"entry metadata"},
                           {"source_id":"source_mmcif","title":f"RCSB mmCIF {pid}","url":meta["download_source"],"source_type":"source_mmcif","accessed_at":meta.get("retrieved_at_utc"),"location":"data/structures"}]
            chains=[]
            for c in entry["chains"]:
                seq_raw=c["polymer_sequence"]
                seq_normalized=self._normalize_polymer_sequence(seq_raw)
                direction=c.get("sequence_direction")
                direction_evidence=[e for e in c.get("role_evidence",[]) if "sequence_direction" in str(e.get("basis","")) or "5′" in str(e.get("basis","")) or "5'" in str(e.get("basis",""))]
                if direction == "5_to_3":
                    seq_5_to_3=seq_normalized
                    orientation={"raw_direction":"5_to_3","standard_direction":"5_to_3","status":"declared_in_chain_manifest","source_reference":c.get("role_evidence",[])}
                else:
                    seq_5_to_3=None
                    orientation={"raw_direction":direction or "unknown","standard_direction":"unknown","status":"not_established","source_reference":direction_evidence}
                if len(seq_normalized) != int(c.get("polymer_sequence_length", len(seq_normalized))):
                    raise DataIntegrityError(f"{pid}/{c['label_asym_id']}: normalized sequence length disagrees with chain manifest")
                rows=by_chain.get((pid,c["label_asym_id"]),[])
                residues=[]
                for r in rows:
                    counts=json.loads(r["coordinate_atom_count_by_model"] or "{}")
                    has_coords=r["has_coordinates"].lower()=="true"
                    is_nucleic= c["polymer_type"] in {"RNA","DNA"}
                    standard={"A","C","G","U"} if c["polymer_type"]=="RNA" else {"DA","DC","DG","DT"}
                    if not is_nucleic:
                        component_class="not_applicable"
                    elif r["mon_id"] in standard:
                        component_class="standard_nucleotide"
                    elif r["mon_id"] == "GTP":
                        component_class="special_chemical_component"
                    else:
                        component_class="nonstandard_or_unclassified"
                    coordinate_status="special_component" if component_class=="special_chemical_component" and has_coords else "observed" if has_coords else "unobserved"
                    residues.append(Residue(pid,c["label_asym_id"],c["auth_asym_id"],c["entity_id"],str(r["label_seq_id"]),self._nullable(r["auth_seq_id"]),self._nullable(r["insertion_code"]),r["mon_id"],self._nullable(r["auth_mon_id"]),r["one_letter_from_entity_sequence"] or None,r["mon_id"],{str(k):int(v) for k,v in counts.items()},coordinate_status,has_coords,component_class))
                if rows and len(rows)!=len(seq_normalized):
                    raise DataIntegrityError(f"{pid}/{c['label_asym_id']}: residue inventory length mismatch")
                obs=sum(r.coordinate_presence for r in residues)
                typ=c["polymer_type"]
                if typ not in {"protein","RNA","DNA","other_polymer"}:
                    typ="other_polymer"
                chains.append(Chain(pid,c["label_asym_id"],c["auth_asym_id"],str(c["entity_id"]),typ,c["role"],c.get("logical_strand_id"),c.get("segment_id"),seq_raw,seq_normalized,seq_5_to_3,orientation,len(seq_normalized),obs,obs/len(seq_normalized) if seq_normalized else 0.0,c.get("role_evidence",[]),c.get("confidence","low"),residues,source_refs))
            methods=meta.get("experimental_methods",[])
            resolutions=meta.get("reported_resolution_values_angstrom",[])
            resolution=float(resolutions[0]) if len(resolutions)==1 else None
            models=[str(x) for x in meta.get("model_numbers",[])]
            self._structures[pid]=Structure(pid,meta.get("title",""),methods,resolution,meta["source_url"],cif_hash,int(meta.get("model_count",len(models))),models,chains,source_refs, "verified" if meta.get("download_status")=="success" else "unresolved",{"adapter_version":self.adapter_version,"schema_version":SCHEMA_VERSION,"source_files":{},"generated_at":datetime.now(timezone.utc).isoformat()})
        for structure in self._structures.values():
            structure.provenance["source_files"]=dict(self._provenance)
        return self._structures

    def load_oligos(self) -> list[ExperimentalOligo]:
        if self._oligos is None:
            data=self._json("data/manifests/experimental_oligo_manifest.json")
            evidence_doc=self._json("data/manifests/oligo_molecule_type_evidence.v1.json")
            evidence_records=evidence_doc.get("records", [])
            evidence_by_id={record.get("oligo_id"):record for record in evidence_records}
            if len(evidence_by_id)!=len(evidence_records):
                raise DataIntegrityError("oligo molecule-type evidence contains duplicate or missing oligo_id")
            self._oligos=[]
            for x in data["oligos"]:
                normalized,steps=self._normalize_oligo_sequence(x["raw_sequence"])
                recorded=x.get("normalized_sequence_5_to_3")
                if normalized != recorded:
                    raise DataIntegrityError(f"{x['oligo_id']}: raw sequence normalization disagrees with manifest")
                if int(x["length_nt"]) != len(recorded):
                    raise DataIntegrityError(f"{x['oligo_id']}: length_nt disagrees with normalized sequence")
                source_id="bravo_2022_ed_table_1"
                ref={"source_id":source_id,"title":"Bravo et al. 2022 Extended Data Table 1","url":x["source_url"],"source_type":"publication_table","accessed_at":data.get("generated_at"),"location":x["source_location"]}
                completeness=x.get("completeness","unknown")
                notes=[] if completeness!="unknown" else ["source manifest does not declare completeness; preserved as unknown"]
                derived=evidence_by_id.get(x["oligo_id"])
                derived_type=derived.get("molecule_type") if derived and derived.get("verification_status")=="verified" else None
                if derived_type not in {None,"DNA","RNA"}:
                    raise DataIntegrityError(f"{x['oligo_id']}: unsupported evidence-derived molecule type")
                sequence_match="not_assessed"
                if derived:
                    source_normalized=self._normalize_oligo_sequence(derived.get("source_sequence_as_printed", ""))[0]
                    sequence_match="exact" if source_normalized==recorded else "mismatch"
                    if sequence_match!=derived.get("sequence_match_status"):
                        raise DataIntegrityError(f"{x['oligo_id']}: primary-table sequence comparison disagrees with evidence record")
                    if derived.get("source_row") != f"{x['condition']} {x['strand_role']}":
                        raise DataIntegrityError(f"{x['oligo_id']}: source table row does not match manifest condition/role")
                if sequence_match=="mismatch":
                    notes.append("论文表格该行与 manifest 原序列不一致；原序列保留，逐字对应待复核")
                self._oligos.append(ExperimentalOligo(x["oligo_id"],x["condition"],x["strand_role"],x["raw_sequence"],recorded,int(x["length_nt"]),"5_to_3",ref,x["source_location"],x["verification_status"],completeness,notes,"experimental_oligo",steps,x.get("paper_mismatch_positions"),"sequence listed 5_to_3 in primary table",derived_type,derived.get("verification_status","unknown") if derived else "unknown",derived))
            guide=data["guide_construct"]
            guide_evidence=evidence_by_id.get(guide["id"])
            guide_match="not_assessed"
            if guide_evidence:
                guide_source_normalized=self._normalize_oligo_sequence(guide_evidence.get("source_sequence_as_printed", ""))[0]
                guide_match="exact" if guide_source_normalized==guide["normalized_spacer"] else "mismatch"
                if guide_match!=guide_evidence.get("sequence_match_status"):
                    raise DataIntegrityError(f"{guide['id']}: primary-table sequence comparison disagrees with evidence record")
            guide_notes=["full scaffold bases not printed; no scaffold sequence added"]
            if guide_match=="mismatch": guide_notes.append("论文列出的 spacer 与 manifest spacer 不一致；保留原始记录，具体 guide 序列待复核")
            if guide_evidence and guide_evidence.get("source_row")!="sgRNA":
                raise DataIntegrityError(f"{guide['id']}: source table row does not identify sgRNA")
            self._oligos.append(ExperimentalOligo(guide["id"],"multiple","gRNA",guide["raw_sequence"],guide["normalized_spacer"],len(guide["normalized_spacer"]),"5_to_3",{"source_id":"bravo_2022_ed_table_1","url":"https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/","source_type":"publication_table","accessed_at":evidence_doc.get("verified_date"),"location":"Extended Data Table 1"},"Extended Data Table 1","partial_source_sequence_only","partial",guide_notes,"experimental_oligo",["retain_disclosed_spacer_only; full scaffold sequence unavailable"],None,"disclosed spacer is 5_to_3",guide_evidence.get("molecule_type") if guide_evidence and guide_evidence.get("verification_status")=="verified" else None,guide_evidence.get("verification_status","unknown") if guide_evidence else "unknown",guide_evidence))
            unknown_ids=set(evidence_by_id)-{o.oligo_id for o in self._oligos}
            if unknown_ids:
                raise DataIntegrityError(f"molecule-type evidence refers to unknown oligo IDs: {sorted(unknown_ids)}")
        return self._oligos

    def load_verified_oligo_residue_rows(self) -> list[dict[str, Any]]:
        """Expose phase-3 reconciliation evidence as normalized records."""
        if self._oligo_residue_map is None:
            rows=self._csv("data/reports/oligo_pdb_alignment.csv")
            self._oligo_residue_map=[]
            for row in rows:
                self._oligo_residue_map.append({**row,"label_seq_id":str(row["label_seq_id"]),"auth_seq_id":self._nullable(row["auth_seq_id"]),"coordinate_available":row["coordinate_available"].lower()=="true","oligo_position":int(row["oligo_position"]) if row["oligo_position"] else None,"mapping_status":row["alignment_status"]})
        return self._oligo_residue_map

    @property
    def provenance(self):
        return {"schema_version":SCHEMA_VERSION,"adapter_version":self.adapter_version,"generator":f"cas9scope_mapping {__version__}","source_files":dict(self._provenance),"generated_at":datetime.now(timezone.utc).isoformat()}
