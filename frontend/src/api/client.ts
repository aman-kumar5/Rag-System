import type {
  QueryRequest, QueryResponse, DocumentUploadResponse,
  DocumentRiskResponse, SimulationRequest, SimulationResponse,
  StandaloneSimulationRequest,
  EvidenceChecklistRequest, EvidenceChecklistResponse, HealthResponse, ClauseInfo,
  PrecedentDetailResponse
} from './types';

const BASE_URL = '/api';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const text = await response.text();
    try {
      const json = JSON.parse(text);
      if (typeof json.detail === 'string') return json.detail;
      if (Array.isArray(json.detail)) {
        return json.detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ');
      }
      return text;
    } catch {
      return text || response.statusText;
    }
  } catch {
    return response.statusText || 'Network request failed';
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  });
  if (!response.ok) {
    const errorMsg = await extractErrorMessage(response);
    throw new ApiError(response.status, errorMsg);
  }
  return response.json();
}

export const api = {
  health: () => request<HealthResponse>('/health'),
  
  query: (data: QueryRequest) =>
    request<QueryResponse>('/query', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  summarizePrecedent: (data: { case_name: string; case_id?: string | null }) =>
    request<PrecedentDetailResponse>('/precedent-summary', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  
  uploadDocument: async (file: File): Promise<DocumentUploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await fetch(`${BASE_URL}/documents/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(response.status, errorMsg);
    }
    return response.json();
  },
  
  getDocumentClauses: (id: string) =>
    request<ClauseInfo[]>(`/documents/${id}/clauses`),
  
  getDocumentRisk: (id: string) =>
    request<DocumentRiskResponse>(`/documents/${id}/risk`),
  
  simulateClause: (id: string, data: SimulationRequest) =>
    request<SimulationResponse>(`/documents/${id}/simulate`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  standaloneSimulate: (data: StandaloneSimulationRequest) =>
    request<SimulationResponse>('/simulate', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  downloadReport: async (id: string): Promise<void> => {
    const response = await fetch(`${BASE_URL}/documents/${id}/report`);
    if (!response.ok) {
      const errorMsg = await extractErrorMessage(response);
      throw new ApiError(response.status, errorMsg);
    }
    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const disposition = response.headers.get('Content-Disposition');
    const filenameMatch = disposition?.match(/filename="?([^"]+)"?/);
    a.download = filenameMatch?.[1] || 'LawLens_Risk_Report.pdf';
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },
  
  getEvidenceChecklist: (data: EvidenceChecklistRequest) =>
    request<EvidenceChecklistResponse>('/evidence-checklist', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
};

