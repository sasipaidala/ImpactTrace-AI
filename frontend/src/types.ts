export type Theme = "dark" | "light" | "system"
export type User = { id: string; name: string; email: string | null; role: string; demo: boolean; preferences: { theme?: Theme } }
export type Session = { user: User; access_token: string }
export type Snapshot = { id: string; revision: string; branch: string; files: number; components: number; created: string }
export type Job = { id: string; repo_id: string; snapshot_id: string | null; status: string; progress: number; stage: string; created: string }
export type Repo = { id: string; name: string; origin: string; private: boolean; url: string | null; snapshots: Snapshot[]; job: Job | null; branches?: string[] }
export type Node = { definition?: boolean; locations?: {path: string; line: number; end: number; definition: boolean}[]; language?: string; id: string; label: string; kind: string; path: string; line: number; end: number; module: string; complexity?: number; signature?: string }
export type Edge = { endpoint?: string; source: string; target: string; kind: string; path: string; line: number; certainty: string }
export type Commit = { sha: string; message: string; timestamp: string | null; files: string[]; matched_paths?: string[]; basis?: string }
export type Graph = {
  warnings?: { path: string; line: number; message: string }[]
  coverage?: { eligible: number; analyzed: number; excluded: number; failed: number; languages: Record<string,number>; unsupported: Record<string,number> }
  nodes: Node[]; edges: Edge[]; issues: { path: string; line: number; message: string }[]; unresolved: { status?: string; source: string; name: string; path: string; line: number; kind: string }[]; limited: boolean
  metrics: { cycles: string[][]; depth: number; degrees: Record<string, { in: number; out: number }>; isolated: string[]; clusters: string[][] }
  commits: Commit[]; repository: string; snapshot: Snapshot
}
export type Activity = { id: string; title: string; created: string; kind: "scan" | "impact" | "incident" }
export type Overview = {
  repositories: number; files: number; components: number; apis: number; dependencies: number; cycles: number;
  incidents: number; depth: number; kinds: Record<string, number>; risk: Record<string, number>; severity: Record<string, number>; activity: Activity[];
}
export type Impact = {
  id: string; title: string; kind: string; snapshot_id: string; created: string;
  result: {
    score: number; risk: string; direct: number; indirect: number; depth: number; paths: string[]; unresolved: number; diff?: string;
    roots: Node[]; affected: (Node & { distance: number; chain: string[] })[];
    factors: { label: string; points: number }[]; changes: { component: string; change: string }[]; checks: string[];
    limitations?: string[]; linksAdded?: string[][]; linksRemoved?: string[][];
    git?: {
      author?: string; title: string; head: string; base: string; head_branch?: string; base_branch?: string;
      merge_base?: string; additions?: number; deletions?: number; files: { path: string; status: string; additions: number; deletions: number }[];
    }
  }
}
export type Frame = { path: string; line: number; function: string }
export type LogRecord = {
  id: string; line: number; timestamp: string | null; severity: string; message: string; exception: string;
  service: string; request_id: string; status_code: number | null; route: string; method: string; frames: Frame[]; timezone_assumed: boolean;
}
export type Incident = {
  id: string; title: string; severity: string; status: string; count: number; first: string | null; last: string | null; message: string;
  records: LogRecord[]; sample_count: number; commits: Commit[]; evidence: { record: string; component: string; path: string; line: number }[];
  candidates: (Node & { score: number; basis: string })[]; missing: string[]; checks: string[]; connections: Edge[];
  deployments: { timestamp: string; label: string; hours_before: number }[]; impact_reports: { id: string; title: string }[];
}
export type Report = { id: string; title: string; kind: string; created: string; snapshot_id: string }
export type Source = { path: string; source: string; url: string | null }
