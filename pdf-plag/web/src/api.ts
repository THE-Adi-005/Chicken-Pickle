export const API =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export async function compareDocs(srcName: string, dstName: string) {
  const r = await fetch(`${API}/api/compare?src=${encodeURIComponent(srcName)}&dst=${encodeURIComponent(dstName)}`);
  if (!r.ok) throw new Error(`Compare failed: ${r.status}`);
  return r.json() as Promise<{ src:string; dst:string; s_txt:number; s_fuse:number }>;
}

export async function getSimilarityMatrix() {
  const r = await fetch(`${API}/api/similarity/matrix`);
  if (!r.ok) throw new Error(`Matrix failed: ${r.status}`);
  return r.json() as Promise<{ docs: string[]; matrix: number[][] }>;
}

export async function compareSections(srcName: string, dstName: string) {
  const r = await fetch(`${API}/api/compare_sections?src=${encodeURIComponent(srcName)}&dst=${encodeURIComponent(dstName)}`);
  if (!r.ok) throw new Error(`Sections failed: ${r.status}`);
  return r.json() as Promise<{ src:string; dst:string; matches: {src_page:number; dst_page:number; score:number; src_snippet:string; dst_snippet:string}[] }>;
}

export async function getBoilerplate() {
  const r = await fetch(`${API}/api/boilerplate`);
  if (!r.ok) throw new Error(`Boilerplate failed: ${r.status}`);
  return r.json() as Promise<{ items: string[] }>;
}

export async function summarizeDoc(name: string) {
  const r = await fetch(`${API}/api/summarize?name=${encodeURIComponent(name)}`);
  if (!r.ok) throw new Error(`Summarize failed: ${r.status}`);
  return r.json() as Promise<{ name:string; summary:string }>;
}

export async function deleteDoc(name: string) {
  const r = await fetch(`${API}/api/docs/${encodeURIComponent(name)}`, { method: 'DELETE' });
  if (!r.ok) throw new Error(`Delete failed: ${r.status}`);
  return r.json() as Promise<{ ok: boolean; docs: { id:number; name:string; about:any }[] }>;
}