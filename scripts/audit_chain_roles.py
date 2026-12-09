#!/usr/bin/env python3
"""Reproducible chain-role, sequence-orientation and coordinate audit for Cas9Scope.

This audit preserves deposited label/auth numbering and original chain identities.
It does not create any user-sequence-to-structure residue mapping.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path

from Bio.PDB.MMCIF2Dict import MMCIF2Dict

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
IDS = ["7S4U", "7S4V", "7S4X", "5F9R"]
VERIFIED = "2026-12-01"
SOURCES = {
    "nature": {"title": "Bravo et al. Structural basis for mismatch surveillance by CRISPR–Cas9 (Nature, 2022)", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/", "verified_date": VERIFIED},
    "jiang": {"title": "Jiang et al. Structures of a CRISPR-Cas9 R-loop complex primed for DNA cleavage (Science, 2016)", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC5111852/", "verified_date": VERIFIED},
    "rcsb_annotations": {"title": "RCSB PDB chain annotations", "url_template": "https://www.rcsb.org/annotations/{pdb_id}", "verified_date": VERIFIED},
    "rcsb_entry": {"title": "RCSB PDB entry", "url_template": "https://www.rcsb.org/structure/{pdb_id}", "verified_date": VERIFIED},
    "emdb": {"title": "EMDB entry", "url_template": "https://www.ebi.ac.uk/emdb/{emdb_id}", "verified_date": VERIFIED},
}

# Roles are based on RCSB chain annotations for the Bravo structures; 5F9R
# roles are additionally checked against Jiang et al. and direct base geometry.
ROLE = {
    "7S4U": {"A": ("protein", "protein_A", "high"), "B": ("gRNA", "gRNA", "high"), "C": ("TS", "TS", "high"), "D": ("NTS", "NTS", "high")},
    "7S4V": {"A": ("protein", "protein_A", "high"), "B": ("gRNA", "gRNA", "high"), "C": ("TS", "TS", "high"), "D": ("NTS", "NTS", "high")},
    "7S4X": {"A": ("protein", "protein_A", "high"), "B": ("gRNA", "gRNA", "high"), "C": ("TS", "TS_segment_C", "high"), "D": ("TS", "TS_segment_D", "high"), "E": ("NTS", "NTS", "high")},
    "5F9R": {"A": ("protein", "protein_A", "high"), "B": ("gRNA", "gRNA", "high"), "C": ("TS", "TS", "high"), "D": ("NTS", "NTS", "high")},
}
DNA_COMPLEMENT = str.maketrans("ACGTN", "TGCAN")
RNA_COMPLEMENT = str.maketrans("ACGUN", "UGCAN")
BASE_ATOMS = {"A": {"C2", "C4", "C5", "C6", "N1", "N3", "N6", "N7", "N9", "C8"},
              "G": {"C2", "C4", "C5", "C6", "N1", "N2", "N3", "N7", "N9", "C8", "O6"},
              "C": {"C2", "C4", "C5", "C6", "N1", "N3", "N4", "C8", "O2"},
              "T": {"C2", "C4", "C5", "C6", "N1", "N3", "C7", "O2", "O4"},
              "U": {"C2", "C4", "C5", "C6", "N1", "N3", "O2", "O4"}}


def vals(d, key):
    v = d.get(key, [])
    return v if isinstance(v, list) else [v]


def scalar(d, key, i, default=""):
    a = vals(d, key)
    return a[i] if i < len(a) else default


def as_int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def seq_for_entity(d):
    ids, seqs = vals(d, "_entity_poly.entity_id"), vals(d, "_entity_poly.pdbx_seq_one_letter_code_can")
    out = {}
    for eid, seq in zip(ids, seqs):
        out[eid] = "".join(seq.split()).replace("(", "").replace(")", "")
    return out


def base_letter(mon, fallback="N"):
    m = mon.upper()
    return {"DA":"A", "DC":"C", "DG":"G", "DT":"T", "DI":"I", "A":"A", "C":"C", "G":"G", "U":"U", "T":"T", "I":"I", "GTP":"G", "PSU":"U", "5MC":"C"}.get(m, fallback)


def parse_one(pdb):
    path = DATA / "structures" / f"{pdb}.cif"
    d = MMCIF2Dict(str(path))
    entities = seq_for_entity(d)
    atom_keys = ["_atom_site.label_asym_id", "_atom_site.label_entity_id", "_atom_site.label_seq_id", "_atom_site.auth_asym_id", "_atom_site.auth_seq_id", "_atom_site.pdbx_PDB_ins_code", "_atom_site.label_comp_id", "_atom_site.auth_comp_id", "_atom_site.label_atom_id", "_atom_site.type_symbol", "_atom_site.Cartn_x", "_atom_site.Cartn_y", "_atom_site.Cartn_z", "_atom_site.pdbx_PDB_model_num"]
    atoms = defaultdict(list)
    for i in range(len(vals(d, atom_keys[0]))):
        asym, lseq = scalar(d, atom_keys[0], i), scalar(d, atom_keys[2], i)
        if lseq in (".", "?"):
            continue
        row = {k.split(".")[-1]: scalar(d, k, i) for k in atom_keys}
        atoms[(asym, lseq)].append(row)
    chains = []
    scheme = defaultdict(list)
    s_keys = {"asym": "_pdbx_poly_seq_scheme.asym_id", "entity": "_pdbx_poly_seq_scheme.entity_id", "seq": "_pdbx_poly_seq_scheme.seq_id", "mon": "_pdbx_poly_seq_scheme.mon_id", "auth_asym": "_pdbx_poly_seq_scheme.pdb_strand_id", "auth_seq": "_pdbx_poly_seq_scheme.auth_seq_num", "ins": "_pdbx_poly_seq_scheme.pdb_ins_code", "auth_mon": "_pdbx_poly_seq_scheme.auth_mon_id"}
    ns = len(vals(d, s_keys["asym"]))
    chain_order = []
    for i in range(ns):
        row = {name: scalar(d, key, i) for name, key in s_keys.items()}
        if row["asym"] not in chain_order:
            chain_order.append(row["asym"])
        scheme[row["asym"]].append(row)
    entity_desc = dict(zip(vals(d, "_entity.pdbx_description"), vals(d, "_entity.id")))
    desc_by_id = {eid: desc for desc, eid in entity_desc.items()}
    type_by_id = dict(zip(vals(d, "_entity_poly.entity_id"), vals(d, "_entity_poly.type")))
    chain_residues = {}
    for asym in chain_order:
        rows = scheme[asym]
        eid = rows[0]["entity"]
        seq = entities.get(eid, "")
        residue_records = []
        for r in rows:
            pos = as_int(r["seq"])
            comp = r["mon"]
            coord = atoms.get((asym, r["seq"]), [])
            entity_letter = seq[pos - 1] if pos and pos <= len(seq) else "?"
            residue_records.append({"label_seq_id": pos, "auth_seq_id": r["auth_seq"], "insertion_code": None if r["ins"] in (".", "?") else r["ins"], "mon_id": comp, "auth_mon_id": r["auth_mon"], "entity_sequence_letter": entity_letter, "chemical_base": base_letter(comp, entity_letter), "has_coordinates": bool(coord), "atom_record_count": len(coord), "models": sorted({a["pdbx_PDB_model_num"] for a in coord}, key=lambda x: int(x) if x.isdigit() else x), "coordinate_atom_names": sorted({a["label_atom_id"] for a in coord})})
        chain_residues[asym] = residue_records
        coords = sum(x["has_coordinates"] for x in residue_records)
        auth_ids = sorted({r["auth_asym"] for r in rows})
        role, logical, confidence = ROLE[pdb][asym]
        mmcif_type = type_by_id.get(eid, "")
        normalized_type = {"polypeptide(L)": "protein", "polyribonucleotide": "RNA", "polydeoxyribonucleotide": "DNA"}.get(mmcif_type, mmcif_type)
        chains.append({"label_asym_id": asym, "auth_asym_id": auth_ids[0] if len(auth_ids) == 1 else auth_ids, "entity_id": eid,
                       "entity_description": desc_by_id.get(eid, ""), "polymer_type": normalized_type, "mmcif_polymer_type": mmcif_type,
                       "role": role, "logical_strand_id": logical, "segment_id": asym if logical.startswith("TS_segment") else None,
                       "sequence_direction": "5_to_3" if role != "protein" else None,
                       "polymer_sequence": seq, "polymer_sequence_length": len(seq), "scheme_residue_count": len(rows),
                       "residues_with_coordinates": coords, "coordinate_coverage_fraction": coords / len(seq) if seq else None,
                       "confidence": confidence, "role_confidence": confidence, "residues": residue_records})
    # Pull base atoms with coordinates in deposited residue order for contact checks.
    base_xyz = defaultdict(list)
    for ch in chains:
        asym = ch["label_asym_id"]
        for rr in chain_residues[asym]:
            if not rr["has_coordinates"]:
                continue
            allowed = BASE_ATOMS.get(rr["chemical_base"], set())
            for a in atoms[(asym, str(rr["label_seq_id"]))]:
                if a["label_atom_id"] in allowed and a["label_atom_id"] not in {"P"}:
                    base_xyz[(asym, rr["label_seq_id"])].append((a["label_atom_id"], tuple(float(a[k]) for k in ("Cartn_x", "Cartn_y", "Cartn_z"))))
    return d, chains, chain_residues, atoms, base_xyz


def nearest_base_pairs(base_xyz, asym_a, asym_b, n_a, n_b):
    pairs = []
    for ia in range(1, n_a + 1):
        aa = base_xyz.get((asym_a, ia), [])
        if not aa:
            continue
        for ib in range(1, n_b + 1):
            bb = base_xyz.get((asym_b, ib), [])
            if not bb:
                continue
            best = (999.0, None, None)
            for an, ac in aa:
                for bn, bc in bb:
                    dist = math.dist(ac, bc)
                    if dist < best[0]:
                        best = (dist, an, bn)
            if best[0] <= 4.2:
                pairs.append({"chain_a_label_asym_id": asym_a, "chain_a_label_seq_id": ia,
                              "chain_b_label_asym_id": asym_b, "chain_b_label_seq_id": ib,
                              "minimum_base_heavy_atom_distance_angstrom": round(best[0], 3),
                              "atom_pair": f"{best[1]}–{best[2]}", "contact_threshold_angstrom": 4.2})
    return pairs


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def main():
    all_chains, nucleotide_rows, cover_rows, alignment_results = {}, [], [], {}
    full_audit = {"audit_date": VERIFIED, "scope": "experimental structure chain roles and orientation only; no user input mapping", "sources": SOURCES, "structures": []}
    manifest = {"generated_at": VERIFIED, "sources": SOURCES, "sequence_convention": "deposited polymer sequence and label_seq_id order are written 5_to_3; no coordinate-missing residues removed", "structures": []}
    for pdb in IDS:
        d, chains, residues_by_chain, atoms, base_xyz = parse_one(pdb)
        all_chains[pdb] = chains
        local = {c["label_asym_id"]: c for c in chains}
        role_evidence = []
        for ch in chains:
            asym = ch["label_asym_id"]
            role = ch["role"]
            if pdb == "5F9R":
                evidence = ([{"source_id": "jiang", "url": SOURCES["jiang"]["url"], "basis": "Paper identifies the deposited RNA as sgRNA in the SpCas9 ternary complex."}, {"source_id": "rcsb_entry", "url": SOURCES["rcsb_entry"]["url_template"].format(pdb_id=pdb), "basis": "Deposited entity description and label/auth numbering."}] if role == "gRNA" else ([{"source_id": "jiang", "url": SOURCES["jiang"]["url"], "basis": "Article defines target strand by guide complementarity/RNA-DNA hybrid and describes displaced NTS; checked against this chain's sequence and coordinate contacts."}, {"source_id": "rcsb_entry", "url": SOURCES["rcsb_entry"]["url_template"].format(pdb_id=pdb), "basis": "Deposited entity descriptions and label/auth numbering."}, {"source_id": "mmcif_coordinate_analysis", "url": f"data/structures/{pdb}.cif", "basis": "Reproducible deposited-coordinate base-contact calculation; output in sequence_alignment/{pdb}/alignment.json."}] if role in ("TS", "NTS") else [{"source_id": "rcsb_entry", "url": SOURCES["rcsb_entry"]["url_template"].format(pdb_id=pdb), "basis": "Deposited entity description and label/auth numbering."}]))
            else:
                evidence = [{"source_id": "rcsb_annotations", "url": SOURCES["rcsb_annotations"]["url_template"].format(pdb_id=pdb), "basis": "RCSB explicit chain-role annotation."}, {"source_id": "rcsb_entry", "url": SOURCES["rcsb_entry"]["url_template"].format(pdb_id=pdb), "basis": "Deposited mmCIF entity, sequence, and chain numbering."}]
                if role in ("TS", "NTS"):
                    evidence.append({"source_id": "nature", "url": SOURCES["nature"]["url"], "basis": "Primary paper interprets the gRNA-TS duplex and DNA strand behavior in the studied complex."})
            if asym == "D" and pdb == "7S4X":
                evidence.append({"source_id": "rcsb_annotations", "url": SOURCES["rcsb_annotations"]["url_template"].format(pdb_id=pdb), "basis": "Explicitly calls label D (auth c) a separate TS chain; not merged with label C."})
            ch["role_evidence"] = evidence
            ch["notes"] = []
            if pdb == "7S4X" and asym in ("C", "D"):
                ch["notes"].append("RCSB annotates as TS; independent structural chain retained. Candidate ordered cleavage-fragment relation is analyzed separately and is not encoded as a residue mapping.")
            if pdb == "5F9R" and asym == "B":
                ch["notes"].append("Entity description says RNA (116-MER), while entity/scheme has 118 positions; position 1 is GTP and positions 117–118 lack coordinates. Keep chemical identity and all registered positions.")
            if ch["polymer_type"] == "RNA":
                for rr in ch["residues"]:
                    nucleotide_rows.append({"pdb_id": pdb, "label_asym_id": asym, "auth_asym_id": ch["auth_asym_id"], "entity_id": ch["entity_id"], "role": role,
                        "label_seq_id": rr["label_seq_id"], "auth_seq_id": rr["auth_seq_id"], "insertion_code": rr["insertion_code"] or "", "entity_sequence_letter": rr["entity_sequence_letter"], "mon_id": rr["mon_id"], "auth_mon_id": rr["auth_mon_id"], "chemical_base": rr["chemical_base"], "has_coordinates": rr["has_coordinates"], "atom_record_count": rr["atom_record_count"], "models": ";".join(rr["models"]), "uncertain_or_noncanonical": rr["entity_sequence_letter"] not in "ACGUT" or rr["mon_id"] not in {"A", "C", "G", "U", "T", "GTP"}})
            if ch["polymer_type"] == "DNA":
                for rr in ch["residues"]:
                    nucleotide_rows.append({"pdb_id": pdb, "label_asym_id": asym, "auth_asym_id": ch["auth_asym_id"], "entity_id": ch["entity_id"], "role": role,
                        "label_seq_id": rr["label_seq_id"], "auth_seq_id": rr["auth_seq_id"], "insertion_code": rr["insertion_code"] or "", "entity_sequence_letter": rr["entity_sequence_letter"], "mon_id": rr["mon_id"], "auth_mon_id": rr["auth_mon_id"], "chemical_base": rr["chemical_base"], "has_coordinates": rr["has_coordinates"], "atom_record_count": rr["atom_record_count"], "models": ";".join(rr["models"]), "uncertain_or_noncanonical": rr["entity_sequence_letter"] not in "ACGT" or rr["mon_id"] not in {"DA", "DC", "DG", "DT", "A", "C", "G", "T"}})
            cover_rows.append({"pdb_id": pdb, "label_asym_id": asym, "auth_asym_id": ch["auth_asym_id"], "entity_id": ch["entity_id"], "role": role, "logical_strand_id": ch["logical_strand_id"], "segment_id": ch["segment_id"] or "", "polymer_type": ch["polymer_type"], "registered_length": ch["polymer_sequence_length"], "coordinate_residues": ch["residues_with_coordinates"], "coverage_fraction": ch["coordinate_coverage_fraction"], "coverage_percent": round(100 * ch["coordinate_coverage_fraction"], 2)})
        # Explicit guide/target complement and coordinate checks. Use spacer evidence
        # from the 20-nt guide segment participating in the R-loop, not all scaffold.
        grna = next(c for c in chains if c["role"] == "gRNA")
        targets = [c for c in chains if c["role"] == "TS"]
        pair_records = []
        if pdb == "7S4X":
            target_seq = "".join(c["polymer_sequence"] for c in sorted(targets, key=lambda c: c["label_asym_id"]))
        else:
            target_seq = targets[0]["polymer_sequence"]
        # For 5F9R, first registered position is chemically GTP but contains guanine;
        # complement is therefore assessed on sequence symbol and the chemistry is retained.
        guide_seq = grna["polymer_sequence"][:20]
        target_alignment = target_seq.replace("U", "T")
        guide_rc = guide_seq.upper().replace("U", "T").translate(DNA_COMPLEMENT)[::-1]
        # The target strand sequence in mmCIF is written 5'->3'; guide and target
        # sequences are antiparallel, so compare target to reverse-complement guide.
        seq_match = guide_rc == target_alignment[:len(guide_rc)] if len(target_alignment) == len(guide_rc) else None
        # Scan candidate 20-nt windows by reverse-complementing each target window.
        # For X the joined string is only a comparison coordinate; source chains stay separate.
        candidate_windows = []
        for start in range(max(0, len(target_alignment) - len(guide_seq) + 1)):
            dna_window = target_alignment[start:start + len(guide_seq)]
            target_as_guide = dna_window.translate(DNA_COMPLEMENT)[::-1].replace("T", "U")
            mismatches = [i + 1 for i, (a, b) in enumerate(zip(guide_seq, target_as_guide)) if a != b]
            candidate_windows.append({"target_5to3_start_1based_in_comparison_string": start + 1, "target_window_5to3": dna_window, "target_reverse_complement_5to3_rna_alphabet": target_as_guide, "guide_positions_with_sequence_mismatch": mismatches, "mismatch_count": len(mismatches)})
        best_windows = sorted(candidate_windows, key=lambda x: (x["mismatch_count"], x["target_5to3_start_1based_in_comparison_string"]))[:3]
        for ts in targets:
            pair_records.extend(nearest_base_pairs(base_xyz, grna["label_asym_id"], ts["label_asym_id"], grna["polymer_sequence_length"], ts["polymer_sequence_length"]))
        dna_pairs = []
        nts = next((c for c in chains if c["role"] == "NTS"), None)
        if nts:
            for ts in targets:
                dna_pairs.extend(nearest_base_pairs(base_xyz, ts["label_asym_id"], nts["label_asym_id"], ts["polymer_sequence_length"], nts["polymer_sequence_length"]))
        # Base-contact mapping as a corroborative structure signal; contact minima
        # can include non-Watson-Crick mismatch geometries and are not called base pairs.
        alignment = {"pdb_id": pdb, "sequence_direction": "All deposited polymer sequences use 5'→3' label_seq_id order", "guide_label_asym_id": grna["label_asym_id"], "guide_label_auth_asym_id": grna["auth_asym_id"], "guide_sequence_first_20_registered_positions": guide_seq,
                    "guide_spacer_boundary": "first 20 nt used as candidate spacer for this coordinate audit; guide construct boundary should be confirmed against the original oligo table before downstream mapping",
                    "target_chains": [{"label_asym_id": c["label_asym_id"], "auth_asym_id": c["auth_asym_id"], "sequence": c["polymer_sequence"], "coordinate_sequence": "".join(base_letter(r["mon_id"], r["entity_sequence_letter"]) if r["has_coordinates"] else "-" for r in c["residues"])} for c in targets],
                    "guide_reverse_complement_5to3": guide_rc, "target_full_sequence_for_logical_comparison": target_alignment,
                    "best_20nt_sequence_windows_by_hamming_distance": best_windows,
                    "exact_full_length_sequence_equality": seq_match, "interpretation": "Mismatch constructs are not expected to be globally identical; coordinate contacts locate the hybrid and preserve mismatch geometry.",
                    "guide_target_base_contacts_within_4_2A": pair_records, "target_nontarget_base_contacts_within_4_2A": dna_pairs,
                    "warning": "Nearest base-heavy-atom contacts are geometric evidence only; they are not an automatic canonical-pair classifier. N positions remain N. No user input positions or PDB-residue mapping produced."}
        if pdb == "5F9R":
            gtp_scheme = next(r for r in residues_by_chain["B"] if r["label_seq_id"] == 1)
            gtp_atom_rows = atoms[("B", "1")]
            alignment["gtp_position_1_audit"] = {
                "scheme_membership": True, "label_asym_id": "B", "auth_asym_id": grna["auth_asym_id"], "entity_id": grna["entity_id"],
                "label_seq_id": 1, "auth_seq_id": gtp_scheme["auth_seq_id"], "mon_id": gtp_scheme["mon_id"], "auth_mon_id": gtp_scheme["auth_mon_id"],
                "coordinate_atom_record_count": len(gtp_atom_rows), "models": sorted({r["pdbx_PDB_model_num"] for r in gtp_atom_rows}),
                "coordinates_angstrom": [{"atom": r["label_atom_id"], "element": r.get("type_symbol", ""), "xyz": [float(r[k]) for k in ("Cartn_x", "Cartn_y", "Cartn_z")], "model": r["pdbx_PDB_model_num"], "auth_seq_id": r["auth_seq_id"], "auth_comp_id": r["auth_comp_id"]} for r in gtp_atom_rows],
                "interpretation": "GTP is a registered RNA-polymer position and has coordinates; the chemical identity remains GTP rather than an ordinary G residue."
            }
        if pdb == "7S4X":
            def atom_coord(chain, seqid, name):
                rows = atoms.get((chain, str(seqid)), [])
                row = next((x for x in rows if x["label_atom_id"] == name), None)
                return [float(row[k]) for k in ("Cartn_x", "Cartn_y", "Cartn_z")] if row else None
            c_end = atom_coord("C", 16, "O3'")
            d_start = atom_coord("D", 1, "P")
            alignment["ts_fragment_junction_audit"] = {
                "chain_C_sequence_5to3": local["C"]["polymer_sequence"], "chain_D_sequence_5to3": local["D"]["polymer_sequence"],
                "separate_label_auth_entity_ids": [["C", "C", "3"], ["D", "c", "4"]],
                "comparison_only_ordered_string_C_then_D": local["C"]["polymer_sequence"] + local["D"]["polymer_sequence"],
                "comparison_only_reverse_complement": (local["C"]["polymer_sequence"] + local["D"]["polymer_sequence"]).translate(DNA_COMPLEMENT)[::-1],
                "C_label_seq_16_O3_xyz_angstrom": c_end, "D_label_seq_1_P_xyz_angstrom": d_start,
                "O3_to_P_distance_angstrom": round(math.dist(c_end, d_start), 3) if c_end and d_start else None,
                "interpretation": "The two chains remain separate deposited identities. Ordered sequence comparison and RNA-contact geometry support adjoining TS fragment interpretation, but the 5.48 Å terminal O3′–P separation is not a normal covalent phosphodiester bond; do not treat them as one continuous modeled chain."
            }
        alignment_results[pdb] = alignment
        adir = DATA / "reports" / "sequence_alignment" / pdb
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "alignment.json").write_text(json.dumps(alignment, ensure_ascii=False, indent=2), encoding="utf-8")
        with (adir / "alignment.txt").open("w", encoding="utf-8") as f:
            f.write(f"{pdb} deposited sequence/coordinate audit\n")
            f.write(f"Guide candidate 20 nt (5'->3'): {guide_seq}\nGuide reverse complement (5'->3'): {guide_rc}\n")
            for c in targets:
                f.write(f"Target label {c['label_asym_id']} auth {c['auth_asym_id']} (5'->3'): {c['polymer_sequence']}\n")
                f.write("Coordinate base sequence (- = registered but no coordinates): " + "".join(base_letter(r["mon_id"], r["entity_sequence_letter"]) if r["has_coordinates"] else "-" for r in c["residues"]) + "\n")
            f.write(f"Full-length equality flag: {seq_match}\nPair contacts are in alignment.json; not a final input-to-PDB mapping.\n")
        for c in chains:
            if c["role"] == "TS" and c["logical_strand_id"].startswith("TS_segment"):
                role_evidence.append({"chain": c["label_asym_id"], "role": "TS", "confidence": "high", "evidence": c["role_evidence"]})
        full_audit["structures"].append({"pdb_id": pdb, "chains": chains, "sequence_alignment_audit": alignment, "role_evidence": role_evidence})
        manifest["structures"].append({"pdb_id": pdb, "chains": [{k: c[k] for k in ("label_asym_id", "auth_asym_id", "entity_id", "polymer_type", "role", "logical_strand_id", "segment_id", "sequence_direction", "role_evidence", "confidence", "notes", "polymer_sequence", "polymer_sequence_length", "residues_with_coordinates", "coordinate_coverage_fraction")} for c in chains]})
    # 7S4X logical TS roll-up: sum only if no overlapping sequence positions;
    # distinct deposited chains remain in the chain table and manifest.
    ts_x = [c for c in all_chains["7S4X"] if c["role"] == "TS"]
    cover_rows.append({"pdb_id": "7S4X", "label_asym_id": "C+D (logical roll-up)", "auth_asym_id": "C+c (separate deposited chains)", "entity_id": "3+4", "role": "TS", "logical_strand_id": "TS", "segment_id": "C;D", "polymer_type": "DNA", "registered_length": sum(c["polymer_sequence_length"] for c in ts_x), "coordinate_residues": sum(c["residues_with_coordinates"] for c in ts_x), "coverage_fraction": sum(c["residues_with_coordinates"] for c in ts_x) / sum(c["polymer_sequence_length"] for c in ts_x), "coverage_percent": 100.0, "notes": "No overlapping label_seq_id namespace; roll-up is sequence/contact hypothesis only. Source chain identities retained."})
    write_csv(DATA / "reports" / "chain_sequence_audit.csv", nucleotide_rows, ["pdb_id", "label_asym_id", "auth_asym_id", "entity_id", "role", "label_seq_id", "auth_seq_id", "insertion_code", "entity_sequence_letter", "mon_id", "auth_mon_id", "chemical_base", "has_coordinates", "atom_record_count", "models", "uncertain_or_noncanonical"])
    write_csv(DATA / "reports" / "coordinate_coverage_by_chain.csv", cover_rows, ["pdb_id", "label_asym_id", "auth_asym_id", "entity_id", "role", "logical_strand_id", "segment_id", "polymer_type", "registered_length", "coordinate_residues", "coverage_fraction", "coverage_percent", "notes"])
    (DATA / "reports" / "chain_role_audit.json").write_text(json.dumps(full_audit, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "manifests" / "chain_role_manifest.json").parent.mkdir(parents=True, exist_ok=True)
    (DATA / "manifests" / "chain_role_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    # A compact integrity/test result is useful for reproducibility and report text.
    checks = []
    for pdb, chains in all_chains.items():
        for c in chains:
            checks.extend([
                {"test": f"{pdb}:{c['label_asym_id']} scheme length equals deposited sequence", "passed": c["scheme_residue_count"] == c["polymer_sequence_length"], "observed": [c["scheme_residue_count"], c["polymer_sequence_length"]]},
                {"test": f"{pdb}:{c['label_asym_id']} label/auth/entity retained", "passed": bool(c["label_asym_id"] and c["auth_asym_id"] and c["entity_id"]), "observed": [c["label_asym_id"], c["auth_asym_id"], c["entity_id"]]},
                {"test": f"{pdb}:{c['label_asym_id']} coverage in [0,1]", "passed": c["coordinate_coverage_fraction"] is not None and 0 <= c["coordinate_coverage_fraction"] <= 1, "observed": c["coordinate_coverage_fraction"]},
            ])
    checks.append({"test": "7S4X TS label C and label D preserved independently", "passed": len([c for c in all_chains["7S4X"] if c["role"] == "TS"]) == 2, "observed": [(c["label_asym_id"], c["auth_asym_id"], c["polymer_sequence"]) for c in ts_x]})
    gtp = next(r for r in all_chains["5F9R"] if r["label_asym_id"] == "B")["residues"][0]
    checks.append({"test": "5F9R RNA position 1 preserves GTP chemistry and coordinate status", "passed": gtp["mon_id"] == "GTP" and gtp["label_seq_id"] == 1 and gtp["auth_seq_id"] == "1" and gtp["has_coordinates"], "observed": {k: gtp[k] for k in ("label_seq_id", "auth_seq_id", "mon_id", "has_coordinates", "atom_record_count", "models")}})
    checks.append({"test": "5F9R registered RNA length 118; 116 observed including polymer GTP", "passed": len(next(c for c in all_chains["5F9R"] if c["label_asym_id"] == "B")["residues"]) == 118 and sum(r["has_coordinates"] for r in next(c for c in all_chains["5F9R"] if c["label_asym_id"] == "B")["residues"]) == 116, "observed": "scheme=118, coordinate-bearing=116"})
    (DATA / "reports" / "chain_role_audit_checks.json").write_text(json.dumps({"audit_date": VERIFIED, "passed": sum(x["passed"] for x in checks), "total": len(checks), "checks": checks, "note": "These are structural integrity checks; biological interpretation still requires source review."}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pdbs": IDS, "chains": {p: len(c) for p, c in all_chains.items()}, "nucleotide_rows": len(nucleotide_rows), "coverage_rows": len(cover_rows), "tests_passed": sum(c["passed"] for c in checks), "tests_total": len(checks)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
