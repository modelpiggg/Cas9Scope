"""Generate real-data mapping examples from verified evidence, not synthetic fixtures."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.mapper import map_experimental_oligo, map_sequence
from cas9scope_mapping.output import write_result


def main():
    adapter=DataAdapter(ROOT)
    out=ROOT/"data/reports/mapping_engine"
    examples=[
        ("7S4U_12-14MM_TS.json",map_experimental_oligo(adapter,"Bravo2022_12-14MM_TS","7S4U")),
        ("7S4V_12-14MM_TS.json",map_experimental_oligo(adapter,"Bravo2022_12-14MM_TS","7S4V")),
        ("7S4V_12-14MM_NTS.json",map_experimental_oligo(adapter,"Bravo2022_12-14MM_NTS","7S4V")),
        ("7S4X_18-20MM_TS_segments.json",map_experimental_oligo(adapter,"Bravo2022_18-20MM_TS","7S4X")),
    ]
    rna=next(c for c in adapter.load_structures()["5F9R"].chains if c.label_asym_id=="B")
    examples.append(("5F9R_PDB_deposited_RNA.json",map_sequence(adapter,rna.sequence_5_to_3,"RNA",pdb_ids=["5F9R"],roles=["gRNA"],allow_reverse_complement=False)))
    for filename,result in examples: write_result(result,out/filename)
    print(f"wrote {len(examples)} source-traceable mapping examples to {out}")


if __name__=="__main__": main()
