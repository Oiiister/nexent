// Registry of knowledge bases whose storage backend is Safetrace.
// Marked by the reserved tag "safetrace" on the knowledge base.

const safetraceIndexes = new Set<string>();

export const SAFETRACE_DOC_API =
  process.env.NEXT_PUBLIC_SAFETRACE_DOC_API || "http://127.0.0.1:8090";

export const SAFETRACE_TAG = "safetrace";

export function setSafetraceKbs(indexNames: string[]): void {
  safetraceIndexes.clear();
  indexNames.forEach((name) => {
    if (name) safetraceIndexes.add(name);
  });
}

export function isSafetraceKb(indexName?: string | null): boolean {
  return !!indexName && safetraceIndexes.has(indexName);
}
