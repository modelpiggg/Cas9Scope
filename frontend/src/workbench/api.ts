import type { AnalysisRequest, ApiError, MappingResult, Oligo, StructureInfo } from './types';

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`接口请求失败 (${response.status})`);
  return response.json() as Promise<T>;
}

export async function loadStructures(signal?: AbortSignal): Promise<StructureInfo[]> {
  const data = await getJson<{ structures: StructureInfo[] }>('/api/structures', signal);
  return data.structures;
}

export async function loadOligos(signal?: AbortSignal): Promise<Oligo[]> {
  const data = await getJson<{ oligos: Oligo[] }>('/api/oligos', signal);
  return data.oligos;
}

export class MappingApiError extends Error {
  constructor(public readonly problem: ApiError, status: number) {
    super(problem.message_zh || `分析请求失败 (${status})`);
    this.name = 'MappingApiError';
  }
}

export async function mapInput(request: AnalysisRequest, signal?: AbortSignal): Promise<MappingResult> {
  const response = await fetch('/api/mappings/sequence', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null) as ApiError | null;
    if (problem?.error_code && problem.message_zh) throw new MappingApiError(problem, response.status);
    throw new Error(`分析服务暂不可用（${response.status}）`);
  }
  return response.json() as Promise<MappingResult>;
}
