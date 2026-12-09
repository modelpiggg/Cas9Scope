#!/usr/bin/env python3
"""Reconcile source-published oligos with deposited polymers and coordinates.

This is an audit/report generator, not a sequence-to-structure mapping engine.
Only uniquely supported exact nucleotide runs are emitted as oligo position maps.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from Bio.Align import PairwiseAligner
from Bio.PDB.MMCIF2Dict import MMCIF2Dict

ROOT = Path(__file__).resolve().parents[1]
TODAY = date.today().isoformat()
NATURE_PDF = "https://www.nature.com/articles/s41586-022-04470-1.pdf#page=20"
NATURE_FULL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC8907077/"
JIANG = "https://pmc.ncbi.nlm.nih.gov/articles/PMC5111852/"

def norm(raw: str) -> str:
    # Remove the printed fluorophore label before extracting nucleotides; its A
    # must never be mistaken for a base.
    raw = re.sub(r"/6-FAM/", "", raw, flags=re.IGNORECASE)
    return re.sub(r"[^ACGTUacgtuNn]", "", raw).upper()

# Verbatim sequence text transcribed from Bravo et al., Extended Data Table 1.
# /6-FAM/ is a label, not a nucleotide. Preserve it in raw_sequence.
OLIGOS = [
    ("Bravo2022_on_target_TS", "on_target", "TS", None, "/6-FAM/agc tga cgt ttg tac tcc agc gtc tca tct tta tgc gtc agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_on_target_NTS", "on_target", "NTS", None, "agc aga aat ctc tgc tga cgc ata aag atg aga cgc tgg agt aca aac gtc agc t", "Nature Extended Data Table 1"),
    ("Bravo2022_6-8MM_TS", "6-8MM", "TS", "6-8", "/6-FAM/agc tga cgt ttg tac tcc agc gtc agt tct tta tgc gtc agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_6-8MM_NTS", "6-8MM", "NTS", "6-8", "agc aga aat ctc tgc tga cgc ata aag aac tga cgc tgg agt aca aac gtc agc tct cg", "Nature Extended Data Table 1"),
    ("Bravo2022_9-11MM_TS", "9-11MM", "TS", "9-11", "/6-FAM/agc tga cgt ttg tac tcc agc gtc tca aga tta tgc gtc agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_9-11MM_NTS", "9-11MM", "NTS", "9-11", "agc aga aat ctc tgc tga cgc ata atc ttg aga cgc tgg agt aca aac gtc agc tct cg", "Nature Extended Data Table 1"),
    ("Bravo2022_12-14MM_TS", "12-14MM", "TS", "12-14", "/6-FAM/agc tga cgt ttg tac tcc agc gtc tca tct aat tgc gtc agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_12-14MM_NTS", "12-14MM", "NTS", "12-14", "agc aga aat ctc tgc tga cgc aat tag atg aga cgc tgg agt aca aac gtc agc tct cg", "Nature Extended Data Table 1"),
    ("Bravo2022_15-17MM_TS", "15-17MM", "TS", "15-17", "/6-FAM/agc tga cgt ttg tac tcc agc gtc tca tct tta acg gtc agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_15-17MM_NTS", "15-17MM", "NTS", "15-17", "agc aga aat ctc tgc tga cgc ccg tta aag atg aga cgc tgg agt aca aac gtc agc tct cg", "Nature Extended Data Table 1"),
    ("Bravo2022_18-20MM_TS", "18-20MM", "TS", "18-20", "/6-FAM/agc tga cgt ttg tac tcc agc gtc tca tct tta tgc cag agc aga gat ttc tgc t", "Nature Extended Data Table 1"),
    ("Bravo2022_18-20MM_NTS", "18-20MM", "NTS", "18-20", "agc aga aat ctc tgc tct ggc ata aag atg aga cgc tgg agt aca aac gtc agc t", "Nature Extended Data Table 1"),
]
GUIDE = {
    "id": "Bravo2022_sgRNA_construct",
    "raw_sequence": "GACGCAUAAAGUAGACGC + 80-mer SpCas9 scaffold",
    "normalized_spacer": "GACGCAUAAAGUAGACGC",
    "full_sequence": None,
    "status": "partial_source_sequence_only",
    "source": "Nature Extended Data Table 1; full scaffold bases are not printed in the table",
}

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def all_occurrences(sequence: str, fragment: str) -> list[int]:
    """Return zero-based starts for every occurrence, including overlaps."""
    if not fragment:
        return []
    return [i for i in range(len(sequence)-len(fragment)+1) if sequence.startswith(fragment, i)]

def align_report(a: str, b: str, mode="local"):
    al = PairwiseAligner()
    al.mode = mode
    al.match_score = 2
    al.mismatch_score = -1
    al.open_gap_score = -3
    al.extend_gap_score = -0.25
    best = al.align(a, b)[0]
    return {"mode":mode,"score": float(best.score), "alignment": str(best),
            "aligned_blocks": [[list(map(int, x)), list(map(int, y))]
                               for x, y in zip(*best.aligned)]}

def main():
    data = ROOT / "data"
    outdir = data / "reports" / "sequence_reconciliation"
    outdir.mkdir(parents=True, exist_ok=True)
    for pid in ("7S4U", "7S4V", "7S4X", "5F9R"):
        (outdir / pid).mkdir(exist_ok=True)

    chain_manifest = load_json(data / "manifests" / "chain_role_manifest.json")
    role_chains = {s["pdb_id"]: s["chains"] for s in chain_manifest["structures"]}
    with (data / "reports" / "chain_sequence_audit.csv").open(encoding="utf-8-sig", newline="") as f:
        residue_rows = list(csv.DictReader(f))
    residues = defaultdict(list)
    for row in residue_rows:
        residues[(row["pdb_id"], row["label_asym_id"])].append(row)
    for rows in residues.values():
        rows.sort(key=lambda x: int(x["label_seq_id"]))
    # Full polymer inventory includes protein as well as nucleic acid chains.
    with (data / "reports" / "residue_coordinate_inventory.csv").open(encoding="utf-8-sig", newline="") as f:
        all_residue_rows = list(csv.DictReader(f))
    all_residues = defaultdict(list)
    for row in all_residue_rows:
        all_residues[(row["pdb_id"], row["label_asym_id"])].append(row)
    for rows in all_residues.values():
        rows.sort(key=lambda x: int(x["label_seq_id"]))

    manifest = {
        "generated_at": TODAY,
        "sources": [
            {"name": "Bravo et al. 2022, Extended Data Table 1", "url": NATURE_PDF, "full_text_url": NATURE_FULL,
             "verified_date": TODAY, "status": "primary_table_transcribed; table includes 55-nt claim in Methods, but one listed 12-14MM NTS normalizes to 59 nt; discrepancy preserved"},
            {"name": "Jiang et al. 2016, Structures of a CRISPR-Cas9 R-loop complex primed for DNA cleavage", "url": JIANG,
             "verified_date": TODAY, "status": "paper accessible; exact synthesized oligo sequences not recovered from article/supplement"},
        ],
        "oligos": [], "guide_construct": GUIDE,
    }
    for oid, condition, strand, mismatch, raw, location in OLIGOS:
        sequence = norm(raw)
        manifest["oligos"].append({"oligo_id": oid, "condition": condition, "strand_role": strand,
            "paper_mismatch_positions": mismatch, "raw_sequence": raw, "normalized_sequence_5_to_3": sequence,
            "length_nt": len(sequence), "source_url": NATURE_PDF, "source_location": location,
            "verification_status": "transcribed_from_primary_pdf; length retained as printed; no correction applied"})
    (data / "manifests" / "experimental_oligo_manifest.json").parent.mkdir(parents=True, exist_ok=True)
    (data / "manifests" / "experimental_oligo_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

    # Matching candidate oligos are limited to same DNA role/condition. The source paper
    # condition is contextual evidence, not proof of a unique raw-oligo alignment.
    pdb_condition = {"7S4U": "12-14MM", "7S4V": "12-14MM", "7S4X": "18-20MM"}
    oligos = manifest["oligos"]
    bycond = {(o["condition"], o["strand_role"]): o for o in oligos}
    all_map_rows, summary = [], {"generated_at": TODAY, "structures": {}}
    for pid, chains in role_chains.items():
        chain_reports=[]
        for ch in chains:
            label, role = ch["label_asym_id"], ch["role"]
            seq = ch["polymer_sequence"]
            rows = residues.get((pid, label), [])
            # Use per-position inventory for coordinate status, retaining all registered positions.
            candidates=[]
            cond=pdb_condition.get(pid)
            if role in ("TS", "NTS") and cond:
                candidates=[bycond[(cond, role)]]
            exact_runs=[]
            for o in candidates:
                oseq=o["normalized_sequence_5_to_3"]
                for start in all_occurrences(oseq,seq):
                    exact_runs.append({"oligo_id":o["oligo_id"],"oligo_start_1":start+1,"oligo_end_1":start+len(seq),"pdb_start_1":1,"pdb_end_1":len(seq),"identity":"exact_full_polymer"})
                # Enumerate every exact local segment and every occurrence, including overlaps.
                for i in range(len(seq)):
                    for j in range(i+1,len(seq)+1):
                        frag=seq[i:j]
                        for pos in all_occurrences(oseq,frag):
                            exact_runs.append({"oligo_id":o["oligo_id"],"oligo_start_1":pos+1,"oligo_end_1":pos+len(frag),"pdb_start_1":i+1,"pdb_end_1":j,"identity":"exact_local_run"})
            # Prefer maximal exact runs; maintain multiple competing intervals where present.
            # All shorter occurrences remain in all_candidates for audit, but mapping
            # ambiguity is based on >=6-nt anchors to avoid single-base coincidences.
            mapping_hits=[h for h in exact_runs if h["pdb_end_1"]-h["pdb_start_1"]+1>=6]
            maximal=[]
            for hit in mapping_hits:
                if not any(x["pdb_start_1"]<=hit["pdb_start_1"] and x["pdb_end_1"]>=hit["pdb_end_1"] and x["oligo_start_1"]<=hit["oligo_start_1"] and x["oligo_end_1"]>=hit["oligo_end_1"] and (x["pdb_end_1"]-x["pdb_start_1"]>hit["pdb_end_1"]-hit["pdb_start_1"]) for x in mapping_hits):
                    maximal.append(hit)
            # Compact dedupe.
            seen=set(); maximal=[h for h in maximal if not ((k:=(h["oligo_id"],h["oligo_start_1"],h["oligo_end_1"],h["pdb_start_1"],h["pdb_end_1"])) in seen or seen.add(k))]
            for block_index, hit in enumerate(sorted(maximal,key=lambda h:(h["pdb_start_1"],h["pdb_end_1"],h["oligo_start_1"])),1):
                hit["block_id"]=f"{pid}_{label}_{block_index:03d}"
            all_candidates=[]; candidate_seen=set()
            for hit in exact_runs:
                key=(hit["oligo_id"],hit["oligo_start_1"],hit["oligo_end_1"],hit["pdb_start_1"],hit["pdb_end_1"])
                if key not in candidate_seen:
                    candidate_seen.add(key)
                    all_candidates.append({"oligo_id":hit["oligo_id"],"oligo_start_1":hit["oligo_start_1"],"oligo_end_1":hit["oligo_end_1"],"pdb_start_1":hit["pdb_start_1"],"pdb_end_1":hit["pdb_end_1"],"identity":hit["identity"]})
            chain_reports.append({"label_asym_id":label,"auth_asym_id":ch["auth_asym_id"],"entity_id":ch["entity_id"],"role":role,
                "polymer_sequence_5_to_3":seq,"polymer_length":len(seq),
                "coordinate_residue_count":sum(r["has_coordinates"].lower()=="true" for r in all_residues.get((pid,label),[])),
                "coordinate_sequence_5_to_3":"".join(r["one_letter_from_entity_sequence"] for r in all_residues.get((pid,label),[]) if r["has_coordinates"].lower()=="true"),
                "coordinate_residues":[{"label_seq_id":r["label_seq_id"],"auth_seq_id":r["auth_seq_id"],"mon_id":r["mon_id"],"auth_mon_id":r["auth_mon_id"],"canonical_letter":r["one_letter_from_entity_sequence"],"atom_record_count":int(r["coordinate_atom_count_all_models"]),"models":r["coordinate_models"]} for r in all_residues.get((pid,label),[]) if r["has_coordinates"].lower()=="true"],
                "exact_source_oligo_runs":maximal,"all_exact_match_intervals":all_candidates,"source_condition_context":cond if role in ("TS","NTS") else None,
                "candidate_oligo_alignments": [
                    {"oligo_id":o["oligo_id"],"orientation":"forward_5_to_3","alignment":align_report(o["normalized_sequence_5_to_3"],seq)}
                    for o in candidates
                ] + [
                    {"oligo_id":o["oligo_id"],"orientation":"reverse_complement_5_to_3","alignment":align_report(o["normalized_sequence_5_to_3"].translate(str.maketrans("ACGT","TGCA"))[::-1],seq)}
                    for o in candidates
                ],"global_candidate_alignments": [
                    {"oligo_id":o["oligo_id"],"orientation":orientation,"alignment":align_report(query,seq,mode="global")}
                    for o in candidates
                    for orientation,query in (("forward_5_to_3",o["normalized_sequence_5_to_3"]),("reverse_complement_5_to_3",o["normalized_sequence_5_to_3"].translate(str.maketrans("ACGT","TGCA"))[::-1]))
                ]})
            for r in rows:
                pos=int(r["label_seq_id"])
                choices=[]
                for h in maximal:
                    if h["pdb_start_1"]<=pos<=h["pdb_end_1"]:
                        opos=h["oligo_start_1"]+(pos-h["pdb_start_1"])
                        choices.append((h["oligo_id"],opos))
                choice_blocks=[]
                for h in maximal:
                    if h["pdb_start_1"]<=pos<=h["pdb_end_1"]:
                        choice_blocks.append(h["block_id"])
                unique=len(set(choices))==1 and len(set(choice_blocks))==1
                ambiguous=len(set(choices))>1 or len(set(choice_blocks))>1
                oid, opos = next(iter(set(choices))) if unique else ("","")
                oligo_base=""
                if unique:
                    oo=next(o for o in oligos if o["oligo_id"]==oid)
                    oligo_base=oo["normalized_sequence_5_to_3"][opos-1]
                status="exact_unique" if unique and oligo_base==r["chemical_base"] else ("ambiguous" if ambiguous else "unresolved")
                if unique and oligo_base!=r["chemical_base"]: status="base_discordance"
                block_ids=[h["block_id"] for h in maximal if h["pdb_start_1"]<=pos<=h["pdb_end_1"] and h["oligo_start_1"]+(pos-h["pdb_start_1"])==opos] if unique else []
                all_map_rows.append({"pdb_id":pid,"label_asym_id":label,"auth_asym_id":ch["auth_asym_id"],"label_seq_id":r["label_seq_id"],"auth_seq_id":r["auth_seq_id"],
                    "experimental_oligo_id":oid,"oligo_position":opos,"pdb_base":r["chemical_base"],"oligo_base":oligo_base,
                    "alignment_status":status,"coordinate_available":r["has_coordinates"],"mapping_orientation":"forward_5_to_3" if unique else "unresolved",
                    "mapping_method":"exact_substring_all_occurrences" if unique else "unresolved","mapping_block_id":block_ids[0] if len(set(block_ids))==1 else "",
                    "confidence":"high" if status=="exact_unique" else "unresolved",
                    "evidence":f"{NATURE_PDF} (Extended Data Table 1); deposited mmCIF polymer sequence; chain_sequence_audit.csv"})
        # Pairwise guide-spacer/TS reverse-complement evidence; source spacer is only 18 nt.
        guide_report={"source_construct":GUIDE,"pdb_gRNA":next(c["polymer_sequence"] for c in chains if c["role"]=="gRNA"),"pdb_gRNA_length":len(next(c["polymer_sequence"] for c in chains if c["role"]=="gRNA"))}
        gseq=guide_report["pdb_gRNA"]
        guide_report["source_spacer_vs_pdb_prefix"]={"source_spacer":GUIDE["normalized_spacer"],"pdb_prefix":gseq[:18],"exact":GUIDE["normalized_spacer"]==gseq[:18],"status":"discrepant; no correction applied",
            "local_alignment":align_report(GUIDE["normalized_spacer"],gseq[:18]),"global_alignment":align_report(GUIDE["normalized_spacer"],gseq[:18],mode="global")}
        tchains=[c for c in chains if c["role"]=="TS"]
        guide_report["ts_reverse_complement_check"]=[]
        comp=str.maketrans("ACGTU","TGCAA")
        for tc in tchains:
            revcomp=tc["polymer_sequence"].translate(comp)[::-1]
            # Duplex 20-nt target region is compared against guide spacer bases; N and unpaired flanks remain visible.
            guide20=gseq[:20].replace("U","T")
            windows=[]
            tsdna=tc["polymer_sequence"].replace("U","T")
            for i in range(max(0,len(tsdna)-19)):
                target_window=tsdna[i:i+20]
                rc=target_window.translate(str.maketrans("ACGTN","TGCAN"))[::-1]
                mismatch_positions=[j+1 for j,(a,b) in enumerate(zip(guide20,rc)) if a!=b]
                windows.append({"ts_label_seq_start_1":i+1,"ts_label_seq_end_1":i+20,"ts_5_to_3_window":target_window,
                    "reverse_complement_5_to_3":rc,"pdb_guide_first20_T_equivalent":guide20,"mismatch_guide_positions_5_to_3":mismatch_positions,
                    "mismatch_count":len(mismatch_positions)})
            best_windows=sorted(windows,key=lambda x:(x["mismatch_count"],x["ts_label_seq_start_1"]))[:3]
            guide_report["ts_reverse_complement_check"].append({"label_asym_id":tc["label_asym_id"],"ts_reverse_complement_5_to_3":revcomp,
                "best_20nt_window_checks_against_pdb_guide_prefix":best_windows,
                "note":"Exhaustive same-chain 20-nt windows are compared after reverse-complementing TS; this is descriptive only and does not override paper position numbering."})
        report={"pdb_id":pid,"chains":chain_reports,"guide_and_ts":guide_report}
        if pid=="7S4X": report["ts_segment_interpretation"]={"logical_order_supported_by_source_oligo":"C positions 1-16 map to experimental TS 7-22; D/auth c positions 1-20 map to experimental TS 23-42","intervening_oligo_nucleotides":0,"pdb_chains_remain_separate":True,"o3prime_to_phosphate_distance_angstrom":5.481,"covalent_continuity_established":False}
        if pid=="5F9R":
            report["experimental_oligo_status"]="exact Jiang oligo sequence not recovered; no PDB-to-oligo position mapping assigned"
            cif=MMCIF2Dict(str(data/"structures"/f"{pid}.cif"))
            wanted={"1","117","118"}; gtp_atoms=[]
            for i,(asym,seqid,comp) in enumerate(zip(cif["_atom_site.label_asym_id"],cif["_atom_site.label_seq_id"],cif["_atom_site.label_comp_id"])):
                if asym=="B" and seqid=="1" and comp=="GTP":
                    gtp_atoms.append({"atom_id":cif["_atom_site.label_atom_id"][i],"model":cif["_atom_site.pdbx_PDB_model_num"][i],"xyz_angstrom":[cif["_atom_site.Cartn_x"][i],cif["_atom_site.Cartn_y"][i],cif["_atom_site.Cartn_z"][i]]})
            slots=[]
            for i,seqid in enumerate(cif["_pdbx_poly_seq_scheme.seq_id"]):
                if cif["_pdbx_poly_seq_scheme.asym_id"][i]=="B" and seqid in wanted:
                    slots.append({"label_asym_id":"B","label_seq_id":seqid,"auth_seq_id":cif["_pdbx_poly_seq_scheme.auth_seq_num"][i],"auth_asym_id":cif["_pdbx_poly_seq_scheme.pdb_strand_id"][i],"mon_id":cif["_pdbx_poly_seq_scheme.mon_id"][i]})
            desc=dict(zip(cif["_entity.id"],cif["_entity.pdbx_description"]))["2"]
            gtp_i=cif["_chem_comp.id"].index("GTP")
            report["gtp_audit"]={"entity_id":"2","entity_description":desc,"scheme_positions_1_117_118":slots,
                "gtp_coordinate_atom_count":len(gtp_atoms),"gtp_atoms":gtp_atoms,"gtp_is_polymer_position_1":True,
                "chem_comp_id":"GTP","chem_comp_name":cif["_chem_comp.name"][gtp_i],"chem_comp_type":cif["_chem_comp.type"][gtp_i],
                "note":"Coordinate absence for 117/118 is checked against atom_site; GTP remains chemically GTP, not ordinary G."}
            atom_positions={cif["_atom_site.label_seq_id"][i] for i,a in enumerate(cif["_atom_site.label_asym_id"]) if a=="B"}
            report["gtp_audit"]["positions_117_118_have_atom_coordinates"]=bool({"117","118"}&atom_positions)
            report["gtp_audit"]["position_117_118_atom_coordinates"]={p:p in atom_positions for p in ("117","118")}
        (outdir/pid/"reconciliation.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        summary["structures"][pid]={"polymer_chains":len(chains),"nucleotide_chains":[c["label_asym_id"] for c in chains if c["role"] in ("gRNA","TS","NTS","unknown")],"sequence_reconciliation":report}

    fields=["pdb_id","label_asym_id","auth_asym_id","label_seq_id","auth_seq_id","experimental_oligo_id","oligo_position","pdb_base","oligo_base","alignment_status","coordinate_available","mapping_orientation","mapping_method","mapping_block_id","confidence","evidence"]
    with (data/"reports"/"oligo_pdb_alignment.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(all_map_rows)

    # Write summary facts; automated assertions are mirrored in tests/test_oligo_reconciliation.py.
    u=next(c["polymer_sequence"] for c in role_chains["7S4U"] if c["role"]=="TS")
    v=next(c["polymer_sequence"] for c in role_chains["7S4V"] if c["role"]=="TS")
    g_u=next(c["polymer_sequence"] for c in role_chains["7S4U"] if c["role"]=="gRNA")
    g_v=next(c["polymer_sequence"] for c in role_chains["7S4V"] if c["role"]=="gRNA")
    ts12=bycond[("12-14MM","TS")]["normalized_sequence_5_to_3"]
    ts18=bycond[("18-20MM","TS")]["normalized_sequence_5_to_3"]
    summary["key_findings"]={"7S4U_TS_exact_source_interval":{"oligo_id":"Bravo2022_12-14MM_TS","oligo_positions_1_based":"3-38","exact":ts12[2:38]==u},
        "7S4U_NTS_exact_source_interval":{"oligo_id":"Bravo2022_12-14MM_NTS","oligo_positions_1_based":"37-53","exact":bycond[("12-14MM","NTS")]["normalized_sequence_5_to_3"][36:53]==next(c["polymer_sequence"] for c in role_chains["7S4U"] if c["role"]=="NTS")},
        "7S4U_vs_7S4V_gRNA":{"lengths":[len(g_u),len(g_v)],"7S4U_equals_7S4V_without_first_G":g_v[1:]==g_u,"source_guide_spacer_exact_in_pdb":GUIDE["normalized_spacer"]==g_v[:18]},
        "7S4V_TS_full_exact_to_source_12-14MM":v in ts12,"7S4V_TS_alignment":align_report(ts12,v),
        "7S4X_TS_C_exact_source_7_22":next(c["polymer_sequence"] for c in role_chains["7S4X"] if c["label_asym_id"]=="C")==ts18[6:22],
        "7S4X_TS_D_exact_source_23_42":next(c["polymer_sequence"] for c in role_chains["7S4X"] if c["label_asym_id"]=="D")==ts18[22:42],
        "5F9R_experimental_oligo_mapping":"unresolved; no exact oligo sequence assigned"}
    (data/"reports"/"sequence_reconciliation_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__": main()
