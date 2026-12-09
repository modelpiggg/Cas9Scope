from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import SCHEMA_VERSION


def validate_result(result: dict[str, Any]) -> None:
    if result.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported mapping schema_version")
    if result.get("mapping_status") not in {"exact_unique","partial","ambiguous","unresolved","no_sequence_match","not_assessed"}:
        raise ValueError("invalid mapping_status")
    for candidate in result.get("candidates",[]):
        if "error" in candidate: continue
        if candidate["mapping_status"] not in {"exact_unique","partial","ambiguous","unresolved","no_sequence_match","not_assessed"}:
            raise ValueError("invalid candidate mapping_status")
        for selection in candidate.get("viewer_selections",[]):
            required={"pdb_id","model_id","model_index","label_asym_id","label_seq_id","coordinate_status"}
            if not required.issubset(selection): raise ValueError(f"Mol* selection missing fields {required-set(selection)}")
            if selection.get("coordinate_presence") is not True or selection["coordinate_status"] not in {"observed","special_component"}:
                raise ValueError("viewer selections require actual atom coordinates")
    # Ensure JSON-safe types before a response is handed to an API/consumer.
    json.dumps(result,ensure_ascii=False,allow_nan=False)


def write_result(result: dict[str, Any], path: str | Path) -> Path:
    validate_result(result)
    target=Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return target
