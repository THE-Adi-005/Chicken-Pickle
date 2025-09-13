import React, { useEffect, useState } from 'react';
import type { DocItem } from './Uploader';
import { compareDocs, compareSections, getBoilerplate, summarizeDoc } from '../api';

interface Props {
  doc: DocItem | null;
  docs: DocItem[];
  onJump?: (targetDoc: string, page: number) => void;
}

export default function RightPane({ doc, docs, onJump }: Props) {
  const [target, setTarget] = useState<string>('');
  const [score, setScore] = useState<number | null>(null);
  const [matches, setMatches] = useState<any[]>([]);
  const [boiler, setBoiler] = useState<string[]>([]);
  const [summary, setSummary] = useState<string>('');
  const [showContext, setShowContext] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setTarget(''); setScore(null); setMatches([]); setShowContext(false); setSummary('');
    if (doc?.name) {
      getBoilerplate().then(r => setBoiler(r.items || [])).catch(()=>setBoiler([]));
    }
  }, [doc?.name]);

  if (!doc) return null;
  const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

  async function onCompare(name: string) {
    if (!doc || !name) return;
    setBusy(true);
    try {
      const s = await compareDocs(doc.name, name);
      setScore(s.s_fuse);
      const sec = await compareSections(doc.name, name);
      setMatches(sec.matches || []);
    } finally { setBusy(false); }
  }

  async function getContext() {
    if (!doc) return;
    setShowContext(true);
    try {
      const r = await summarizeDoc(doc.name);
      setSummary(r.summary || '');
    } catch { setSummary(''); }
  }

  return (
    <div>
      <h3 className="section-title">About</h3>
      <div className="kv">
        <div className="label">Text</div><div>{pct(doc.about.pct_text)}</div>
        <div className="label">Images</div><div>{pct(doc.about.pct_img)}</div>
        <div className="label">Diagrams</div><div>{pct(doc.about.pct_diag)}</div>
        <div className="label">Code</div><div>{pct(doc.about.pct_code)}</div>
      </div>

      <hr className="hr" />
      <button className="btn primary" onClick={getContext}>Get context</button>
      {showContext && (
        <div style={{ marginTop:10 }}>
          {summary ? <div className="small" style={{ lineHeight:1.4 }}>{summary}</div>
                   : <div className="small">No context available.</div>}
        </div>
      )}

      {boiler && boiler.length > 0 && (
        <>
          <hr className="hr" />
          <h3 className="section-title">Boilerplate (common across PDFs)</h3>
          <ul className="small" style={{ paddingLeft: 16 }}>
            {boiler.map((b, i) => <li key={i}>{b}</li>)}
          </ul>
        </>
      )}

      <hr className="hr" />
      <h3 className="section-title">Compare</h3>
      <div style={{ display:'grid', gap:10 }}>
        <div className="label">Select another PDF:</div>
        <select
          className="select"
          value={target}
          onChange={(e) => { const v = e.target.value; setTarget(v); onCompare(v); }}
        >
          <option value="">— choose —</option>
          {docs.filter(d => d.id !== doc.id).map(d => (
            <option key={d.id} value={d.name}>{d.name}</option>
          ))}
        </select>

        {busy && <div className="small">Computing similarity…</div>}

        {score !== null && (
          <>
            <div className="small">Similarity score</div>
            <div className="score">
              <div className="bar"><span style={{ width: `${Math.max(0, Math.min(100, score*100))}%` }} /></div>
              <div style={{ width:58, textAlign:'right' }}>{(score*100).toFixed(1)}%</div>
            </div>

            {matches.length > 0 && (
              <>
                <div className="small" style={{ marginTop: 8 }}>Top similar sections (click to jump)</div>
                <ul className="small" style={{ paddingLeft: 14, display:'grid', gap:8 }}>
                  {matches.map((m, i) => (
                    <li key={i} style={{ cursor:'pointer' }}
                        onClick={() => onJump && target && onJump(target, m.dst_page)}>
                      <strong>Pg {m.src_page} → Pg {m.dst_page}</strong> — {(m.score*100).toFixed(0)}%<br/>
                      <span style={{ opacity:.85 }}>{m.dst_snippet}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
