from __future__ import annotations

from dataclasses import dataclass

DNA = set("ACGTRYSWKMBDHVN")
RNA = set("ACGURYSWKMBDHVN")
COMP_DNA = str.maketrans("ACGTRYSWKMBDHVN", "TGCAYRSWMKVHDBN")
COMP_RNA = str.maketrans("ACGURYSWKMBDHVN", "UGCAYRSWMKVHDBN")
IUPAC_SETS = {
    "A": set("A"), "C": set("C"), "G": set("G"), "T": set("T"), "U": set("U"),
    "R": set("AG"), "Y": set("CTU"), "S": set("GC"), "W": set("ATU"),
    "K": set("GTU"), "M": set("AC"), "B": set("CGTU"), "D": set("AGTU"),
    "H": set("ACTU"), "V": set("ACG"), "N": set("ACGTU"),
}


@dataclass(frozen=True)
class PreparedSequence:
    raw: str
    normalized: str
    molecule_type: str
    direction: str
    length: int
    reverse_complement: str | None
    normalization_steps: tuple[str, ...]


def prepare_sequence(raw: str, molecule_type: str, direction: str = "5_to_3", make_reverse_complement: bool = True) -> PreparedSequence:
    if not isinstance(raw, str) or not raw:
        raise ValueError("sequence must be a non-empty string")
    kind = molecule_type.upper()
    if kind not in {"DNA", "RNA"}:
        raise ValueError("molecule_type must be DNA or RNA")
    if direction not in {"5_to_3", "3_to_5", "unknown"}:
        raise ValueError("direction must be 5_to_3, 3_to_5, or unknown")
    seq = "".join(raw.split()).upper()
    allowed = DNA if kind == "DNA" else RNA
    invalid = [(i + 1, c) for i, c in enumerate(seq) if c not in allowed]
    if invalid:
        places = ", ".join(f"{c}@{i}" for i, c in invalid[:10])
        raise ValueError(f"invalid {kind} character(s): {places}")
    steps = ["remove_whitespace", "uppercase"] if seq != raw else []
    if direction == "3_to_5":
        seq = seq[::-1]
        steps.append("reverse_to_5_to_3")
    rc = seq.translate(COMP_DNA if kind == "DNA" else COMP_RNA)[::-1] if make_reverse_complement else None
    return PreparedSequence(raw, seq, kind, "5_to_3" if direction != "unknown" else "unknown", len(seq), rc, tuple(steps))


def compatible(a: str, b: str, pairing_mode: str = "same_type") -> bool | None:
    """True/False for definite compatibility; None if either side is ambiguous."""
    x, y = a.upper(), b.upper()
    if pairing_mode == "rna_dna_complement":
        if x == "U": x = "T"
        if y == "U": y = "T"
        # For a duplex comparison, caller supplies symbols already oriented as a pair.
        comp = {"A":"T", "T":"A", "C":"G", "G":"C"}
        if x in comp and y in comp:
            return comp[x] == y
        return None
    if x not in IUPAC_SETS or y not in IUPAC_SETS:
        return False
    if x in "ACGTU" and y in "ACGTU":
        return x == y
    return None if IUPAC_SETS[x] & IUPAC_SETS[y] else False


def base_relation(a: str | None, b: str | None, pairing_mode: str = "same_type") -> str:
    if a is None or b is None:
        return "gap"
    result=compatible(a,b,pairing_mode)
    if result is True:
        return "identical" if a.upper()==b.upper() else "compatible_but_indeterminate"
    if result is None:
        return "compatible_but_indeterminate"
    return "incompatible"
