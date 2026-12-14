// A proposal is handed off once in the current tab. Its content never enters the URL.
let draft: { id: string; snapshot: string; path: string; source: string } | undefined

export function storeReviewDraft(snapshot: string, path: string, source: string) {
  const id = crypto.randomUUID()
  draft = { id, snapshot, path, source }
  return "/app/simulator?" + new URLSearchParams({ snapshot, path, proposal: id })
}

export function readReviewDraft(id: string | null, snapshot: string, path: string) {
  return draft?.id === id && draft.snapshot === snapshot && draft.path === path ? draft.source : undefined
}

export function clearReviewDraft(id: string | null) {
  if (draft?.id === id) draft = undefined
}
