/** 导视安装联（S11）专用 API 封装：版本牌目、分区安装联、回执回传、终版核验与开放评估。 */
import { request } from './client'

export type SlipItem = {
  明细id?: number
  牌体编号: string
  安装区域: string
  安装位置: string
  指向区域: string
  关联开放点?: string
  序号?: number
}

export type Receipt = {
  回执编号: string
  明细id?: number
  牌体编号: string
  联编号?: string
  slip_id?: number
  版本编号?: string
  版本号?: string
  安装区域?: string
  安装位置要求?: string
  指向要求?: string
  实际安装位置: string
  实际指向区域: string
  位置相符?: boolean
  指向相符?: boolean
  符合版本要求?: boolean
  安装人?: string
  安装班组?: string
  回传时间?: string
  批次号?: string
  凭据编号?: string
  凭据说明?: string
  状态?: string
  补交?: boolean
  备注?: string
}

export type Slip = {
  id: number
  status: string
  pending?: boolean
  abnormal?: boolean
  联编号: string
  联名称?: string
  版本编号?: string
  版本号: string
  导视版本?: string
  安装区域: string
  载体形式?: string
  领用班组?: string
  领用人?: string
  联系电话?: string
  下发时间?: string
  领用时间?: string
  备注说明?: string
  items: SlipItem[]
  receipts: Receipt[]
}

export type SignVersion = {
  id: number
  status: string
  版本编号: string
  版本号: string
  版本名称?: string
  导视版本?: string
  关联布展终版?: string
  发布时间?: string
  负责人?: string
  备注说明?: string
  specs: SlipItem[]
}

export type BatchResult = {
  ok: boolean
  partial?: boolean
  message: string
  批次号?: string
  total: number
  success: number
  failed: number
  results: Array<{ index: number; 牌体编号: string; ok: boolean; message: string; receipt?: Receipt }>
  slip?: { id: number; 联编号: string; status: string; 安装区域: string; 版本号: string; 明细数: number; 回执数: number; 符合要求数: number; 待回传牌体: string[] }
}

export type SignAssessment = {
  牌体编号: string
  安装区域: string
  关联开放点?: string
  本版要求: { 安装位置: string; 指向区域: string }
  核验状态: string
  已按本版布设: boolean
  规格等价可沿认: boolean
  等价依据: string
  本版回执: Evidence | null
  旧版回执: Evidence[]
  待办联: { 联编号: string; 状态: string; 安装区域: string; 版本号: string }
}

export type Evidence = {
  回执编号: string
  联编号: string
  联状态?: string
  版本号: string
  版本编号?: string
  安装区域?: string
  回传时间?: string
  批次号?: string
  安装人?: string
  凭据编号?: string
  实际安装位置?: string
  实际指向区域?: string
  联面位置?: string
  联面指向?: string
  符合要求?: boolean
  补交?: boolean
  路径?: string
}

export type OpenEvaluation = {
  ok: boolean
  开放点: string
  版本编号: string
  版本号: string
  策略: string
  策略说明?: string
  approved: boolean
  decision: string
  核准路径: 'current_version' | 'equivalence' | null
  message: string
  评估时间?: string
  牌体评估: SignAssessment[]
  blockers: Array<{ 牌体编号: string; 原因: string; 旧证: { 联编号: string; 回执编号: string; 版本号: string } | null; 要求: string }>
  证据链: Evidence[]
  严格补确认建议: Array<{ 牌体编号: string; 新版联: string; 说明: string }>
  可选处理: string[]
}

export type OpenApplication = {
  id: number
  status: string
  申请编号: string
  开放点: string
  版本号: string
  版本编号: string
  策略: string
  申请单位: string
  申请人: string
  申请时间: string
  备注说明?: string
  评估结论: OpenEvaluation
  裁定结论: string
  裁定人: string
  裁定时间: string
}

export type Verification = {
  ok: boolean
  核验时间: string
  版本编号: string
  版本号: string
  版本名称: string
  关联布展终版?: string
  范围区域: string
  zones: Array<{
    安装区域: string
    牌体总数: number
    本版已装: number
    同规格可沿认: number
    版本变更待改装: number
    本版不符: number
    未安装: number
    本版完成率: number
    严格核验可验收: boolean
    牌体: SignAssessment[]
  }>
  summary: {
    牌体总数: number
    本版已按版布设: number
    同规格旧证可沿认: number
    '版本变更/不符待处理': number
    未安装: number
    严格全量完成: boolean
  }
  结论说明: string
}

export type TraceResult = {
  ok: boolean
  牌体编号: string
  版本牌目: Array<{ 版本编号: string; 版本号: string; 版本名称: string; 状态: string; 发布时间?: string; 牌目: SlipItem }>
  回执: Receipt[]
  回执按版次计数: Record<string, number>
  回执总数: number
  说明: string
}

export type Summary = {
  导视版本数: number
  已发布版本数: number
  安装联总数: number
  安装联状态分布: Record<string, number>
  回执总数: number
  符合版本要求回执: number
  补交回执数: number
  开放申请数: number
  最新版本号: string
  最新版核验: Verification['summary']
}

async function getJson<T>(path: string): Promise<T> {
  const response = await request(path)
  const data = (await response.json().catch(() => null)) as T | null
  if (!response.ok) {
    const detail = (data as { detail?: string } | null)?.detail
    throw new Error(detail || `接口返回 ${response.status}`)
  }
  return data as T
}

async function postJson<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  const data = (await response.json().catch(() => null)) as T | null
  if (!response.ok) {
    const detail = (data as { detail?: string } | null)?.detail
    throw new Error(detail || `接口返回 ${response.status}`)
  }
  return data as T
}

function qs(params: Record<string, string>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== '' && value !== undefined && value !== null) search.set(key, value)
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const signageApi = {
  summary: () => getJson<Summary>('/api/signage-install/summary'),
  versions: () => getJson<{ ok: boolean; items: SignVersion[]; total: number }>('/api/signage-install/versions'),
  slips: (filters: Record<string, string> = {}) =>
    getJson<{ items: Slip[]; total: number }>(`/api/signage-install/slips${qs(filters)}`),
  slip: (id: number) => getJson<Slip>(`/api/signage-install/slips/${id}`),
  issueSlip: (body: Record<string, unknown>) =>
    postJson<{ ok: boolean; message: string; entry: Slip }>('/api/signage-install/slips', body),
  claimSlip: (id: number, body: Record<string, unknown> = {}) =>
    postJson<{ ok: boolean; message: string; entry: Slip }>(`/api/signage-install/slips/${id}/claim`, body),
  receipt: (id: number, body: Record<string, unknown>) =>
    postJson<{ ok: boolean; message: string; receipt: Receipt }>(`/api/signage-install/slips/${id}/receipts`, body),
  receiptByCode: (body: Record<string, unknown>) =>
    postJson<{ ok: boolean; message: string; receipt: Receipt }>('/api/signage-install/receipts', body),
  batchReceipt: (id: number, receipts: Array<Record<string, unknown>>, batchNo = '') =>
    postJson<BatchResult>(`/api/signage-install/slips/${id}/receipts/batch`, {
      批次号: batchNo,
      receipts,
    }),
  receipts: (filters: Record<string, string> = {}) =>
    getJson<{ items: Receipt[]; total: number }>(`/api/signage-install/receipts${qs(filters)}`),
  trace: (code: string) => getJson<TraceResult>(`/api/signage-install/trace${qs({ 牌体编号: code })}`),
  verification: (version = 'latest', zone = '') =>
    getJson<Verification>(`/api/signage-install/final-verification${qs({ 版本号: version, 安装区域: zone })}`),
  evaluate: (gate: string, version = 'latest', policy = 'equivalence') =>
    getJson<OpenEvaluation>(`/api/signage-install/open-evaluation${qs({ 开放点: gate, 版本号: version, 策略: policy })}`),
  createApplication: (body: Record<string, unknown>) =>
    postJson<{ ok: boolean; message: string; application: OpenApplication }>('/api/signage-install/open-applications', body),
  applications: () => getJson<{ ok: boolean; items: OpenApplication[]; total: number }>('/api/signage-install/open-applications'),
  ruling: (id: number, body: Record<string, unknown>) =>
    postJson<{ ok: boolean; message: string; entry: OpenApplication }>(`/api/signage-install/open-applications/${id}/ruling`, body),
  reset: () => postJson<{ ok: boolean; message: string; summary: Summary }>('/api/signage-install/reset', {}),
}

/** 下载单张分区安装联的现场联单 CSV（版本要求 + 逐牌回执对照）。 */
export async function downloadSlipSheet(slip: Slip): Promise<void> {
  const response = await request(`/api/signage-install/slips/${slip.id}/sheet`)
  if (!response.ok) throw new Error('安装联联单导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `导视安装联-${slip.联编号}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}
