from __future__ import annotations

import re
from pathlib import Path
from typing import Literal
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from pydantic import ValidationError

from cas9scope_mapping.adapter import DataAdapter, DataIntegrityError
from cas9scope_mapping.alignment import AlignmentEnumerationLimit
from cas9scope_mapping.mapper import map_experimental_oligo, map_sequence, map_sequence_v12
from cas9scope_mapping.preprocess import prepare_sequence
from .schemas import (AnalysisRequest, AnalysisRequestV12, AnalysisResponse, AnalysisResponseV12, ApiError, ApiErrorV12,
    GuideTargetDuplexRequest, GuideTargetDuplexResponse, GuideTargetDuplexError,
    GuideTargetProjectionRequest, GuideTargetProjectionResponse, ProjectionError)
from cas9scope_mapping.semiglobal import CandidateLimitExceeded
from cas9scope_mapping.duplex import analyze_duplex, DuplexInputError, DuplexTracebackOverflow
from cas9scope_mapping.projection import project_guide_target, ProjectionInputError, ProjectionOverflow

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALLOWED_PDB_IDS = frozenset({"7S4U", "7S4V", "7S4X", "5F9R"})
PDB_ID_PATTERN = re.compile(r"^(7S4U|7S4V|7S4X|5F9R)$")
adapter = DataAdapter(PROJECT_ROOT)

app = FastAPI(title="Cas9Scope structure API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
# Structure inventory responses contain every polymer residue across all four
# reference structures. Compress large JSON responses on the wire while
# preserving the decoded API payload and all scientific fields.
app.add_middleware(
    GZipMiddleware,
    minimum_size=1024,
    exclude_content_types=(
        "application/grpc", "application/gzip", "application/x-gzip", "application/zip",
        "audio/*", "font/woff", "font/woff2", "image/avif", "image/gif", "image/jpeg",
        "image/png", "image/webp", "text/event-stream", "video/*", "chemical/x-mmcif",
    ),
)


class ApiContractError(Exception):
    def __init__(self, code: str, message_zh: str, status_code: int, details: dict[str, Any] | None = None):
        self.code=code; self.message_zh=message_zh; self.status_code=status_code; self.details=details or {}


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(request: Request, exc: RequestValidationError):
    safe_errors=[{"loc":e.get("loc"),"type":e.get("type"),"msg":e.get("msg")} for e in exc.errors()]
    payload=ApiError(error_code="invalid_input",message_zh="请求参数无效，请检查必填字段、序列字符和参数取值。",details={"validation_errors":safe_errors})
    return JSONResponse(status_code=422,content=payload.model_dump(mode="json"))


@app.exception_handler(ApiContractError)
async def contract_error_handler(request: Request, exc: ApiContractError):
    error_model=ApiErrorV12 if getattr(request.state,"api_version",None)=="1.2" else ApiError
    payload=error_model(request_id=getattr(request.state,"request_id",None),error_code=exc.code,message_zh=exc.message_zh,details=exc.details)
    return JSONResponse(status_code=exc.status_code,content=payload.model_dump(mode="json"))


@app.exception_handler(DataIntegrityError)
async def data_integrity_error_handler(request: Request, exc: DataIntegrityError):
    error_model=ApiErrorV12 if getattr(request.state,"api_version",None)=="1.2" else ApiError
    payload=error_model(request_id=getattr(request.state,"request_id",None),error_code="data_integrity_error",message_zh="结构或来源数据完整性校验失败；本次分析已停止。",details={"reason":str(exc)})
    return JSONResponse(status_code=500,content=payload.model_dump(mode="json"))


@app.exception_handler(AlignmentEnumerationLimit)
async def candidate_limit_error_handler(request: Request, exc: AlignmentEnumerationLimit):
    payload=ApiError(request_id=getattr(request.state,"request_id",None),error_code="candidate_limit_exceeded",message_zh="最优比对候选数量超过枚举上限；未选择或截断候选。",details={"reason":str(exc)})
    return JSONResponse(status_code=422,content=payload.model_dump(mode="json"))


@app.exception_handler(CandidateLimitExceeded)
async def candidate_limit_v12_error_handler(request: Request, exc: CandidateLimitExceeded):
    payload=ApiErrorV12(request_id=getattr(request.state,"request_id",None),error_code="candidate_limit_exceeded",message_zh="最优比对映射假设超过 10,000 项；未截断或选择候选。",details=exc.details)
    return JSONResponse(status_code=422,content=payload.model_dump(mode="json"))


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    code="structure_not_found" if exc.status_code==404 else "internal_error"
    message="未找到请求的结构或资源。" if exc.status_code==404 else "请求无法处理。"
    error_model=ApiErrorV12 if getattr(request.state,"api_version",None)=="1.2" else ApiError
    payload=error_model(request_id=getattr(request.state,"request_id",None),error_code=code,message_zh=message,details={"detail":exc.detail})
    return JSONResponse(status_code=exc.status_code,content=payload.model_dump(mode="json"),headers=exc.headers)


@app.exception_handler(Exception)
async def internal_error_handler(request: Request, exc: Exception):
    error_model=ApiErrorV12 if getattr(request.state,"api_version",None)=="1.2" else ApiError
    payload=error_model(request_id=getattr(request.state,"request_id",None),error_code="internal_error",message_zh="服务内部错误；请使用 request_id 查询日志。",details={"exception_type":type(exc).__name__})
    return JSONResponse(status_code=500,content=payload.model_dump(mode="json"))


def _pdb_id(value: str) -> str:
    pdb_id = value.upper()
    if not PDB_ID_PATTERN.fullmatch(pdb_id) or pdb_id not in ALLOWED_PDB_IDS:
        raise HTTPException(status_code=404, detail="未知的结构 ID")
    return pdb_id


def _duplex_payload_result(raw: Any) -> tuple[int, dict[str, Any]]:
    request_id = raw.get("request_id") if isinstance(raw, dict) else None
    if isinstance(raw, dict) and raw.get("duplex_schema_version") not in (None, "1.0"):
        payload = GuideTargetDuplexError(request_id=request_id, error_code="unsupported_version", message_zh="不支持该 Duplex API 版本。", details={"supported_versions": ["1.0"]})
        return 422, payload.model_dump(mode="json")
    if isinstance(raw, dict) and ((raw.get("scoring_profile_id") not in (None, "guide_target_global")) or (raw.get("scoring_profile_version") not in (None, "1.0.0")) or (raw.get("max_optimal_tracebacks") not in (None, 10000))):
        payload = GuideTargetDuplexError(request_id=request_id, error_code="unsupported_parameter", message_zh="不支持请求中的评分配置或候选预算参数。", details={"supported_profile_id": "guide_target_global", "supported_profile_version": "1.0.0", "max_optimal_tracebacks": 10000})
        return 422, payload.model_dump(mode="json")
    try:
        validated = GuideTargetDuplexRequest.model_validate(raw)
    except Exception as exc:
        errs = exc.errors() if hasattr(exc, "errors") else []
        safe = [{"loc": list(e.get("loc", ())), "type": e.get("type", "value_error")} for e in errs]
        payload = GuideTargetDuplexError(request_id=request_id, error_code="invalid_input", message_zh="Duplex 请求字段无效；请检查必填字段、版本和参数。", details={"validation_errors": safe})
        return 422, payload.model_dump(mode="json")
    body = validated.model_dump(mode="json")
    try:
        result = analyze_duplex(body)
        return 200, GuideTargetDuplexResponse.model_validate(result).model_dump(mode="json")
    except DuplexTracebackOverflow as exc:
        payload = GuideTargetDuplexError(request_id=validated.request_id, error_code="candidate_limit_exceeded", message_zh="最优对齐路径超过 10,000 条上限；未返回不完整候选。", details=exc.details)
        return 422, payload.model_dump(mode="json")
    except DuplexInputError as exc:
        payload = GuideTargetDuplexError(request_id=validated.request_id, error_code=exc.code, message_zh=exc.message_zh, details=exc.details)
        status = 422
        return status, payload.model_dump(mode="json")
    except Exception as exc:
        payload = GuideTargetDuplexError(request_id=validated.request_id, error_code="internal_error", message_zh="Duplex 分析服务内部错误；未生成分析结论。", details={"exception_type": type(exc).__name__})
        return 500, payload.model_dump(mode="json")


@app.post("/api/analysis/guide-target", response_model=GuideTargetDuplexResponse)
async def analyze_guide_target(request: Request):
    """Independent, versioned, sequence-only guide/target duplex endpoint."""
    try:
        raw = await request.json()
    except Exception:
        status, payload = 422, GuideTargetDuplexError(error_code="invalid_input", message_zh="请求体必须是有效 JSON。").model_dump(mode="json")
        return JSONResponse(status_code=status, content=payload)
    status, payload = _duplex_payload_result(raw)
    if status == 200:
        return payload
    return JSONResponse(status_code=status, content=payload)


def _projection_payload_result(raw: Any) -> tuple[int, dict[str, Any]]:
    request_id = raw.get("request_id") if isinstance(raw, dict) else None
    if not isinstance(raw, dict):
        return 422, ProjectionError(request_id=request_id, error_code="invalid_input", message_zh="请求体必须是 JSON 对象。 ").model_dump(mode="json")
    if raw.get("projection_schema_version") != "1.0":
        return 422, ProjectionError(request_id=request_id, error_code="unsupported_version", message_zh="不支持该 Projection API 版本。", details={"supported_versions": ["1.0"]}).model_dump(mode="json")
    try:
        parsed = GuideTargetProjectionRequest.model_validate(raw)
    except ValidationError as exc:
        safe = [{"loc": list(e["loc"]), "type": e["type"], "msg": e["msg"]} for e in exc.errors()]
        return 422, ProjectionError(request_id=request_id, error_code="invalid_input", message_zh="Projection 请求字段无效；请检查快照、候选标识和两侧来源参数。", details={"validation_errors": safe}).model_dump(mode="json")
    try:
        result = project_guide_target(adapter, parsed.model_dump(mode="python"))
        return 200, GuideTargetProjectionResponse.model_validate(result).model_dump(mode="json")
    except ProjectionOverflow as exc:
        payload = ProjectionError(request_id=parsed.request_id, error_code="candidate_limit_exceeded", message_zh="Guide/Target 联合投影假设超过 256 项；未返回不完整候选。", details={"overflow": True, "candidate_limit": 256, "candidate_count_lower_bound": exc.count_lower_bound, "candidate_count_exact": exc.count_exact, "count_unit": "compatible_guide_target_mapping_candidate_pair", "counting_scope": "single_request_all_models_and_physical_chains", "search_complete": True, "returned_candidates_complete": False}).model_dump(mode="json")
        return 422, payload
    except ProjectionInputError as exc:
        status = 500 if exc.code == "data_integrity_error" else 422
        return status, ProjectionError(request_id=parsed.request_id, error_code=exc.code, message_zh=exc.message_zh, details=exc.details).model_dump(mode="json")
    except DataIntegrityError as exc:
        return 500, ProjectionError(request_id=parsed.request_id, error_code="data_integrity_error", message_zh="来源或结构数据完整性检查失败，投影已停止。", details={"reason": str(exc)}).model_dump(mode="json")
    except (DuplexInputError, DuplexTracebackOverflow) as exc:
        return 422, ProjectionError(request_id=parsed.request_id, error_code="invalid_input", message_zh="Duplex 快照无法重建，未生成结构投影。", details={"reason": str(exc)}).model_dump(mode="json")
    except Exception as exc:
        return 500, ProjectionError(request_id=parsed.request_id, error_code="internal_error", message_zh="Projection 服务内部错误；未生成结构选择。", details={"exception_type": type(exc).__name__}).model_dump(mode="json")


@app.post("/api/projections/guide-target", response_model=GuideTargetProjectionResponse)
async def project_guide_target_route(request: Request):
    """Independent, stateless projection contract; does not modify Mapping or Duplex APIs."""
    try:
        raw = await request.json()
    except Exception:
        payload = ProjectionError(error_code="invalid_input", message_zh="请求体必须是有效 JSON。 ").model_dump(mode="json")
        return JSONResponse(status_code=422, content=payload)
    status, payload = _projection_payload_result(raw)
    return payload if status == 200 else JSONResponse(status_code=status, content=payload)


# Compatibility export: legacy request property names are explicit aliases in
# AnalysisRequest; unknown request keys are rejected (extra="forbid").
SequenceMappingRequest = AnalysisRequest


class OligoMappingRequest(BaseModel):
    pdb_id: str
    oligo_id: str


@app.get("/api/health")
def health():
    return {"status": "ok", "pdb_ids": sorted(ALLOWED_PDB_IDS)}


@app.get("/api/structures")
def structures():
    result = []
    for pdb_id, structure in adapter.load_structures().items():
        metadata = adapter._json(f"data/structures/{pdb_id}.metadata.json")
        result.append({
            "pdb_id": pdb_id,
            "title": structure.title,
            "experimental_method": structure.experimental_method,
            "resolution_angstrom": structure.resolution_angstrom,
            "model_count": structure.model_count,
            "model_ids": structure.model_ids,
            "source_url": structure.source_url,
            "download_url": metadata.get("download_source"),
            "file_size_bytes": metadata.get("mmcif_size_bytes"),
            "file_sha256": structure.file_hash,
            "chains": [{
                "label_asym_id": chain.label_asym_id,
                "auth_asym_id": chain.auth_asym_id,
                "entity_id": chain.entity_id,
                "polymer_type": chain.polymer_type,
                "role": chain.biological_role,
                "logical_strand_id": chain.logical_strand_id,
                "segment_id": chain.segment_id,
                "sequence_5_to_3": chain.sequence_5_to_3,
                "sequence_raw": chain.sequence_raw,
                "sequence_normalized": chain.sequence_normalized,
                "sequence_orientation": chain.sequence_orientation,
                "sequence_length": chain.sequence_length,
                "coordinate_residue_count": chain.coordinate_residue_count,
                "coordinate_coverage": chain.coordinate_coverage,
                "residues": [{
                    "label_seq_id": residue.label_seq_id,
                    "auth_seq_id": residue.auth_seq_id,
                    "insertion_code": residue.insertion_code,
                    "mon_id": residue.mon_id,
                    "auth_mon_id": residue.auth_mon_id,
                    "canonical": residue.canonical,
                    "component_id": residue.component_id,
                    "chemical_component_class": residue.chemical_component_class,
                    "atom_count_by_model": residue.atom_count_by_model,
                    "coordinate_status": "observed" if residue.coordinate_presence else "not_assessed" if residue.coordinate_status == "not_assessed" else "unobserved",
                    "component_kind": "special_component" if residue.chemical_component_class in {"special_chemical_component", "nonstandard_or_unclassified"} else "standard_nucleotide",
                    "coordinate_presence": residue.coordinate_presence,
                } for residue in chain.residues],
            } for chain in structure.chains],
        })
    return {"schema_version": "1.0", "structures": result}


@app.get("/api/structures/{pdb_id}/metadata")
def structure_metadata(pdb_id: str):
    pdb_id = _pdb_id(pdb_id)
    return adapter._json(f"data/structures/{pdb_id}.metadata.json")


@app.get("/api/structures/{pdb_id}/cif")
def structure_cif(pdb_id: str):
    pdb_id = _pdb_id(pdb_id)
    path = (PROJECT_ROOT / "data" / "structures" / f"{pdb_id}.cif").resolve()
    if path.parent != (PROJECT_ROOT / "data" / "structures").resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="结构文件不存在")
    return FileResponse(path, media_type="chemical/x-mmcif", filename=f"{pdb_id}.cif")


@app.get("/api/oligos")
def oligos():
    return {"oligos": [{
        "oligo_id": oligo.oligo_id,
        "condition": oligo.condition,
        "strand_role": oligo.strand_role,
        "raw_sequence": oligo.raw_sequence,
        "normalized_sequence": oligo.normalized_sequence,
        "sequence_length": oligo.sequence_length,
        "verification_status": oligo.verification_status,
        "completeness": oligo.completeness,
        "source_reference": oligo.source_reference,
        "sequence_kind": oligo.sequence_kind,
        "normalization_steps": oligo.normalization_steps,
        "paper_mismatch_positions": oligo.paper_mismatch_positions,
        "sequence_orientation": oligo.sequence_direction,
        "sequence_orientation_status": oligo.sequence_orientation_status,
        "molecule_type": oligo.molecule_type,
        "molecule_type_status": oligo.molecule_type_status,
        "molecule_type_evidence": oligo.molecule_type_evidence,
        "notes": oligo.notes,
    } for oligo in adapter.load_oligos()]}


@app.post("/api/mappings/sequence")
async def mapping_from_sequence(http_request: Request):
    """Dispatch the same URL by explicit body schema version; absent means legacy 1.1."""
    try:
        body=await http_request.json()
    except Exception as exc:
        http_request.state.api_version="1.1"
        raise ApiContractError("invalid_input","请求体不是有效 JSON。",422) from exc
    if not isinstance(body,dict):
        http_request.state.api_version="1.1"
        raise ApiContractError("invalid_input","请求体必须是 JSON 对象。",422)
    supplied_version=body.get("schema_version")
    if supplied_version is None or supplied_version=="1.1":
        http_request.state.api_version="1.1"
    elif supplied_version=="1.2":
        http_request.state.api_version="1.2"
        supplied_id=body.get("request_id")
        http_request.state.request_id=supplied_id if isinstance(supplied_id,str) and 1<=len(supplied_id)<=128 else str(uuid4())
    else:
        http_request.state.api_version="1.2"
        supplied_id=body.get("request_id")
        http_request.state.request_id=supplied_id if isinstance(supplied_id,str) and 1<=len(supplied_id)<=128 else str(uuid4())
    version,parsed=parse_mapping_request(body)
    http_request.state.api_version=version
    if version=="1.1":
        legacy=parsed
        http_request.state.request_id=legacy.request_id
        return _mapping_from_sequence_v11(legacy)
    request=parsed
    http_request.state.request_id=request.request_id
    return _mapping_from_sequence_v12(request)


def parse_mapping_request(body: dict[str, Any]):
    """Validate and dispatch API contract versions before legacy extra=forbid validation."""
    version=body.get("schema_version")
    if version is None or version=="1.1":
        legacy_body=dict(body); legacy_body.pop("schema_version",None)
        try:
            return "1.1",AnalysisRequest.model_validate(legacy_body)
        except ValidationError as exc:
            raise ApiContractError("invalid_input","请求参数无效，请检查必填字段和参数取值。",422,{"validation_errors":[{"loc":["body",*e["loc"]],"type":e["type"],"msg":e["msg"]} for e in exc.errors()]}) from exc
    if version!="1.2":
        raise ApiContractError("unsupported_version","不支持该 API schema_version；可用版本为 1.1 和 1.2。",422,{"schema_version":version,"supported_versions":["1.1","1.2"]})
    method=body.get("alignment_method","semi_global")
    if method not in {"exact","global","semi_global"}:
        raise ApiContractError("unsupported_parameter","v1.2 当前支持 exact、global、semi_global；local/auto 不在本版新契约中。",422,{"parameter":"alignment_method","value":method,"supported":["exact","global","semi_global"]})
    profile=body.get("alignment_config_version","semi_global_v1")
    if profile not in {"legacy_v1_1","semi_global_v1"}:
        raise ApiContractError("unsupported_parameter","不支持该 alignment_config_version。",422,{"parameter":"alignment_config_version","value":profile,"supported":["legacy_v1_1","semi_global_v1"]})
    pairing=body.get("pairing_mode","same_type")
    if pairing not in {"same_type","rna_dna_pairing"}:
        raise ApiContractError("unsupported_parameter","不支持该 pairing_mode。",422,{"parameter":"pairing_mode","value":pairing,"supported":["same_type","rna_dna_pairing"]})
    try:
        parsed=AnalysisRequestV12.model_validate(body)
    except ValidationError as exc:
        raise ApiContractError("invalid_input","v1.2 请求参数无效，请检查字段、类型和取值。",422,{"validation_errors":[{"loc":["body",*e["loc"]],"type":e["type"],"msg":e["msg"]} for e in exc.errors()]}) from exc
    if parsed.alignment_method=="semi_global" and parsed.alignment_config_version!="semi_global_v1":
        raise ApiContractError("unsupported_parameter","semi_global 方法必须使用 semi_global_v1 评分配置。",422,{"alignment_method":parsed.alignment_method,"alignment_config_version":parsed.alignment_config_version})
    return "1.2",parsed


def _mapping_from_sequence_v11(request: SequenceMappingRequest):
    pdb_id = _pdb_id(request.pdb_id)
    if request.experimental_condition is not None:
        raise ApiContractError("unsupported_parameter","当前版本尚未定义可验证的实验条件筛选语义；请暂不提交该参数。",422,{"parameter":"experimental_condition"})
    source_ref=request.source_reference.model_dump(exclude_none=True) if request.source_reference else None
    selected_oligo=None
    effective_molecule_type=request.molecule_type
    if request.sequence_source=="experimental_oligo":
        oligo_id=source_ref["oligo_id"]
        selected_oligo=next((o for o in adapter.load_oligos() if o.oligo_id==oligo_id),None)
        if selected_oligo is None:
            raise ApiContractError("invalid_input","实验 oligo ID 不存在于已核验 manifest。",422,{"oligo_id":oligo_id})
        if selected_oligo.molecule_type_status!="verified" or selected_oligo.molecule_type not in {"DNA","RNA"}:
            raise ApiContractError("invalid_input","该实验 Oligo 缺少可用的原始文献分子类型证据，不能提交。",422,{"oligo_id":oligo_id,"molecule_type":selected_oligo.molecule_type,"molecule_type_status":selected_oligo.molecule_type_status})
        if request.molecule_type!=selected_oligo.molecule_type:
            raise ApiContractError("invalid_input","客户端分子类型与服务端核验的 Oligo 来源类型不一致。",422,{"oligo_id":oligo_id,"expected_molecule_type":selected_oligo.molecule_type})
        effective_molecule_type=selected_oligo.molecule_type
    try:
        prepared=prepare_sequence(request.sequence_raw,effective_molecule_type,request.sequence_orientation,False)
    except ValueError as exc:
        raise ApiContractError("invalid_input","序列格式无效，请检查分子类型、方向和 IUPAC 字符。",422,{"reason":str(exc)}) from exc
    normalized=prepared.normalized
    if request.sequence_source=="custom" and source_ref is not None:
        source_ref={**source_ref,"verification_status":"user_asserted_unverified"}
    if request.label_asym_id and request.sequence_source!="pdb_polymer":
        known={c.label_asym_id for c in adapter.load_structures()[pdb_id].chains}
        if request.label_asym_id not in known:
            raise ApiContractError("chain_not_found","指定的 label_asym_id 不属于所选 PDB 结构。",404,{"pdb_id":pdb_id,"label_asym_id":request.label_asym_id})
    if request.sequence_source=="experimental_oligo":
        oligo_id=source_ref["oligo_id"]
        oligo=selected_oligo
        if normalized != oligo.normalized_sequence:
            raise ApiContractError("invalid_input","输入序列与所选实验 oligo 的登记序列不一致。",422,{"oligo_id":oligo_id})
        if request.molecule_type!=oligo.molecule_type or (request.role and request.role!=oligo.strand_role):
            raise ApiContractError("invalid_input","实验 oligo 的分子类型或链角色与来源记录不一致。",422,{"oligo_id":oligo_id,"expected_molecule_type":oligo.molecule_type,"expected_role":oligo.strand_role})
        if request.alignment_method!="auto" or request.sequence_orientation!="5_to_3" or not request.reverse_complement or request.pairing_mode!="same_type":
            raise ApiContractError("unsupported_parameter","实验 oligo 使用已核验的来源区间映射；不接受会被忽略的比对参数。",422)
        raw_result=map_experimental_oligo(adapter,oligo_id,pdb_id)
        source_ref=oligo.source_reference
        raw_result.setdefault("provenance",{})["molecule_type_evidence"]={
            "molecule_type":oligo.molecule_type,
            "verification_status":oligo.molecule_type_status,
            "evidence":oligo.molecule_type_evidence,
        }
    elif request.sequence_source=="pdb_polymer":
        label=request.label_asym_id or source_ref["label_asym_id"]
        structure=adapter.load_structures().get(pdb_id)
        chain=next((c for c in structure.chains if c.label_asym_id==label),None) if structure else None
        if chain is None: raise ApiContractError("chain_not_found","指定的 label_asym_id 不属于所选 PDB 结构。",404,{"pdb_id":pdb_id,"label_asym_id":label})
        if chain.sequence_5_to_3 is None: raise ApiContractError("unsupported_parameter","该聚合物链的 5′→3′方向尚未核验，不能作为标准方向参考序列。",422,{"pdb_id":pdb_id,"label_asym_id":label})
        if normalized != chain.sequence_normalized:
            raise ApiContractError("invalid_input","输入序列与指定链的 PDB 登记聚合物序列不一致。",422,{"pdb_id":pdb_id,"label_asym_id":label})
        raw_result=map_sequence(adapter,request.sequence_raw,request.molecule_type,direction=request.sequence_orientation,pdb_ids=[pdb_id],roles=[request.role] if request.role else None,label_asym_ids=[label],allow_reverse_complement=request.reverse_complement,method=request.alignment_method,pairing_mode=request.pairing_mode)
        source_ref={"source_id":f"rcsb_{pdb_id}_{label}","source_type":"PDB_deposited_polymer","url":structure.source_url,"label_asym_id":label,"file_sha256":structure.file_hash}
    else:
        raw_result=map_sequence(adapter,request.sequence_raw,request.molecule_type,direction=request.sequence_orientation,pdb_ids=[pdb_id],roles=[request.role] if request.role else None,label_asym_ids=[request.label_asym_id] if request.label_asym_id else None,allow_reverse_complement=request.reverse_complement,method=request.alignment_method,pairing_mode=request.pairing_mode)
    return _analysis_response(request,normalized,source_ref,raw_result,list(prepared.normalization_steps),prepared.direction)


def _mapping_from_sequence_v12(request: AnalysisRequestV12):
    pdb_id=_pdb_id(request.pdb_id)
    pdb_ids=[_pdb_id(value) for value in (request.pdb_ids or [pdb_id])]
    if len(pdb_ids)!=len(set(pdb_ids)):
        raise ApiContractError("invalid_input","pdb_ids 不得重复。",422,{"parameter":"pdb_ids"})
    if pdb_id not in pdb_ids:
        raise ApiContractError("invalid_input","pdb_ids 必须包含主参考 pdb_id。",422,{"parameter":"pdb_ids","pdb_id":pdb_id})
    if request.experimental_condition is not None:
        raise ApiContractError("unsupported_parameter","当前版本没有可验证的 experimental_condition 筛选语义。",422,{"parameter":"experimental_condition"})
    try:
        validated=prepare_sequence(request.sequence_raw,request.molecule_type,"5_to_3",False)
    except ValueError as exc:
        raise ApiContractError("invalid_input","序列字符与声明的 DNA/RNA 类型不符，或序列方向参数无效。",422,{"reason":str(exc)}) from exc
    source_ref=request.source_reference.model_dump(exclude_none=True) if request.source_reference else None
    evidence_source="user_supplied"; source_status="not_assessed"; orientation_status="unknown"
    role=request.role; label=request.label_asym_id
    if request.sequence_source=="experimental_oligo":
        oligo_id=source_ref["oligo_id"]
        oligo=next((o for o in adapter.load_oligos() if o.oligo_id==oligo_id),None)
        if oligo is None:
            raise ApiContractError("invalid_input","实验 Oligo ID 不存在于可信来源清单。",422,{"oligo_id":oligo_id})
        if oligo.molecule_type_status!="verified" or oligo.molecule_type not in {"DNA","RNA"}:
            raise ApiContractError("invalid_input","该实验 Oligo 缺少已核验分子类型证据，不能提交。",422,{"oligo_id":oligo_id,"molecule_type_status":oligo.molecule_type_status})
        if request.molecule_type!=oligo.molecule_type:
            raise ApiContractError("invalid_input","请求分子类型与服务端来源证据不一致。",422,{"expected_molecule_type":oligo.molecule_type})
        if request.sequence_orientation!="5_to_3":
            raise ApiContractError("unsupported_parameter","实验 Oligo 的来源方向由原始表格确认；v1.2 不接受覆盖来源方向的声明。",422,{"parameter":"sequence_orientation","expected":"5_to_3"})
        if validated.normalized!=oligo.normalized_sequence:
            raise ApiContractError("invalid_input","请求序列与该实验 Oligo 原始来源记录不一致。",422,{"oligo_id":oligo_id})
        if request.role not in (None,"unknown",oligo.strand_role):
            raise ApiContractError("invalid_input","请求链角色与实验 Oligo 来源记录不一致。",422,{"expected_role":oligo.strand_role})
        source_status="partially_verified" if oligo.completeness=="partial" else "verified" if oligo.completeness=="complete" and oligo.verification_status=="verified" else "unresolved"
        evidence_source="experimental"; role=oligo.strand_role
        orientation_status="verified" if oligo.sequence_orientation_status not in {"unknown","not_assessed","unresolved"} else "unresolved"
        source_ref={"source_id":oligo.source_reference.get("source_id"),"source_type":"publication_table","title":oligo.source_reference.get("title"),"url":oligo.source_reference.get("url"),"location":oligo.source_location,"oligo_id":oligo.oligo_id,"orientation_evidence":oligo.sequence_orientation_status,"molecule_type_evidence":oligo.molecule_type_evidence,"completeness":oligo.completeness,"verification_status":oligo.verification_status}
    elif request.sequence_source=="pdb_polymer":
        if pdb_ids!=[pdb_id]:
            raise ApiContractError("unsupported_parameter","PDB deposited polymer 来源必须限定在其所属单一 PDB 结构。",422,{"parameter":"pdb_ids"})
        label=label or source_ref["label_asym_id"]
        structure=adapter.load_structures()[pdb_id]
        chain=next((c for c in structure.chains if c.label_asym_id==label),None)
        if chain is None: raise ApiContractError("chain_not_found","指定物理链不属于所选结构。",404,{"pdb_id":pdb_id,"label_asym_id":label})
        if chain.polymer_type not in {"DNA","RNA"}:
            raise ApiContractError("unsupported_parameter","仅支持 DNA/RNA 聚合物链作为输入来源。",422,{"polymer_type":chain.polymer_type})
        if chain.sequence_5_to_3 is None:
            raise ApiContractError("unsupported_parameter","该链的 5′→3′登记序列未核验，不能提交。",422,{"label_asym_id":label})
        if chain.polymer_type!=request.molecule_type:
            raise ApiContractError("invalid_input","PDB 链分子类型与请求不一致。",422,{"expected_molecule_type":chain.polymer_type})
        if request.sequence_orientation!="5_to_3" or validated.normalized!=chain.sequence_5_to_3:
            raise ApiContractError("invalid_input","PDB polymer 来源必须逐字使用该物理链已核验的 5′→3′登记序列。",422,{"pdb_id":pdb_id,"label_asym_id":label})
        evidence_source="pdb_deposited"; source_status="verified" if structure.verification_status=="verified" else "unresolved"
        orientation_status="verified"; role=chain.biological_role
        source_ref={"source_id":f"rcsb_{pdb_id}_{label}","source_type":"PDB_deposited_polymer","url":structure.source_url,"label_asym_id":label,"auth_asym_id":chain.auth_asym_id,"entity_id":chain.entity_id,"file_sha256":structure.file_hash,"orientation_evidence":chain.sequence_orientation}
    elif source_ref:
        source_ref={**source_ref,"source_type":"user_supplied","verification_status":"not_assessed"}

    if request.sequence_source!="pdb_polymer" and label is not None:
        if not any(c.label_asym_id==label for c in adapter.load_structures()[pdb_id].chains):
            raise ApiContractError("chain_not_found","指定的 label_asym_id 不属于所选 PDB 结构。",404,{"pdb_id":pdb_id,"label_asym_id":label})
    try:
        raw=map_sequence_v12(adapter,request.sequence_raw,request.molecule_type,request.sequence_orientation,
            orientation_status,pdb_ids=pdb_ids,role=role,label_asym_id=label,
            allow_reverse_complement=request.reverse_complement,method=request.alignment_method,
            pairing_mode=request.pairing_mode,profile_name=request.alignment_config_version,
            analysis_evidence_source=evidence_source,source_sequence_status=source_status,
            source_reference=source_ref,request_id=request.request_id)
    except CandidateLimitExceeded:
        raise
    except ValueError as exc:
        raise ApiContractError("unsupported_parameter","所选序列和比对参数组合当前不受支持。",422,{"reason":str(exc)}) from exc
    return AnalysisResponseV12.model_validate(raw).model_dump(mode="json")


@app.post("/api/mappings/oligo")
def mapping_from_oligo(request: OligoMappingRequest):
    pdb_id = _pdb_id(request.pdb_id)
    try:
        return map_experimental_oligo(adapter, request.oligo_id, pdb_id)
    except KeyError as exc:
        raise ApiContractError("invalid_input","experimental_oligo_manifest 中不存在该 oligo_id。",404,{"oligo_id":request.oligo_id}) from exc


def _analysis_response(request: AnalysisRequest, normalized: str, source_reference: dict[str, Any] | None, raw: dict[str, Any], normalization_steps: list[str], normalized_orientation: str):
    candidates=raw.get("candidates",[])
    mapped_units=candidates or raw.get("segments",[])
    positions=[]; columns=[]; selections=[]; ranges=[]; residues=[]; unresolved=[]; confidence=[]
    coordinate_counts={"observed":0,"unobserved":0,"special_component":0,"not_assessed":0}
    for candidate in mapped_units:
        if "error" in candidate:
            unresolved.append(candidate); continue
        alignment=candidate.get("alignment",{})
        for column in alignment.get("columns",[]): columns.append({"candidate_id":candidate.get("mapping_id"),**column})
        for position in candidate.get("positions",[]):
            reference=candidate.get("reference",candidate)
            physical=None
            model_ids=[]
            if position.get("label_seq_id") is not None:
                try:
                    structure=adapter.load_structures()[request.pdb_id]
                    chain=next(c for c in structure.chains if c.label_asym_id==reference.get("label_asym_id"))
                    residue=next(r for r in chain.residues if r.label_seq_id==str(position["label_seq_id"]))
                    model_ids=structure.model_ids or list(residue.atom_count_by_model) or ["1"]
                    physical={"pdb_id":reference.get("pdb_id"),"model_id":str(model_ids[0]),"label_asym_id":reference.get("label_asym_id"),"label_seq_id":position.get("label_seq_id"),"auth_asym_id":reference.get("auth_asym_id"),"auth_seq_id":position.get("auth_seq_id")}
                except (KeyError,StopIteration):
                    physical=None
            positions.append({"candidate_id":candidate.get("mapping_id"),**position,"physical_residue_identity":physical})
            status=position.get("coordinate_status","not_assessed")
            if status in coordinate_counts: coordinate_counts[status]+=1
            if position.get("mapping_status") in {"unresolved","ambiguous"}: unresolved.append(position)
            if physical is not None:
                for model_id in model_ids:
                    identity={**physical,"model_id":str(model_id)}
                    if identity not in residues: residues.append(identity)
        selections.extend(candidate.get("viewer_selections",[]))
        ranges.extend(candidate.get("highlight_ranges",[]))
        if candidate.get("confidence"):
            confidence.append({"candidate_id":candidate.get("mapping_id"),**candidate["confidence"]})
    if raw.get("mapping_status")=="unresolved" and raw.get("reason"):
        unresolved.append({"mapping_status":"unresolved","reason":raw["reason"]})
    first_alignment=next((c.get("alignment",{}) for c in candidates if c.get("alignment")),{})
    viewer_policy="automatic_exact_unique" if raw.get("mapping_status")=="exact_unique" and selections else "user_choice_required" if raw.get("mapping_status")=="partial" and any(c.get("preview_residue_identities") for c in candidates) else "not_selectable"
    payload={**raw,"schema_version":"1.1","request_id":request.request_id,"sequence_raw":request.sequence_raw,"normalized_sequence":normalized,"molecule_type":request.molecule_type,"input_orientation":request.sequence_orientation,"normalized_orientation":normalized_orientation,"normalization_steps":normalization_steps,"sequence_source":request.sequence_source,"source_reference":source_reference,"provenance":{**raw.get("provenance",{}),"request_source_reference":source_reference},"alignment_parameters":first_alignment.get("parameters",{}),"alignment_candidates":candidates,"alignment_columns":columns,"position_mappings":positions,"coordinate_status":coordinate_counts,"physical_residue_identity":residues,"molstar_selections":selections,"highlight_ranges":ranges,"viewer_selection_policy":viewer_policy,"warnings":raw.get("warnings",[]),"unresolved":unresolved,"confidence_factors":confidence}
    return AnalysisResponse.model_validate(payload).model_dump(mode="json")

