from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from cas9scope_mapping.adapter import DataAdapter
from cas9scope_mapping.mapper import map_sequence
from cas9scope_mapping.output import write_result


def main():
    p=argparse.ArgumentParser(description="Map an input nucleotide sequence to Cas9Scope reference structures")
    p.add_argument("--sequence",required=True)
    p.add_argument("--type",required=True,choices=["DNA","RNA"])
    p.add_argument("--direction",default="5_to_3",choices=["5_to_3","3_to_5","unknown"])
    p.add_argument("--pdb",nargs="*",default=None)
    p.add_argument("--role",nargs="*",default=None)
    p.add_argument("--method",default="auto",choices=["auto","exact","global","local"])
    p.add_argument("--no-reverse-complement",action="store_true")
    p.add_argument("--pairing-mode",default="same_type",choices=["same_type","rna_dna_pairing"])
    p.add_argument("--label-asym-id",nargs="*",default=None)
    p.add_argument("--condition",default=None)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    adapter=DataAdapter(ROOT)
    result=map_sequence(adapter,args.sequence,args.type,args.direction,args.pdb,args.role,args.label_asym_id,allow_reverse_complement=not args.no_reverse_complement,method=args.method,pairing_mode=args.pairing_mode,condition=args.condition)
    write_result(result,args.output)
    print(json.dumps({"mapping_status":result["mapping_status"],"candidate_count":len(result.get("candidates",[])),"output":str(Path(args.output).resolve())},ensure_ascii=False))


if __name__=="__main__": main()
