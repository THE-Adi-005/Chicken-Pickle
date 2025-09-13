import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { getSimilarityMatrix } from '../api';

function useContainerSize() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const obs = new ResizeObserver(entries => {
      const e = entries[0];
      setW(Math.floor(e.contentRect.width));
    });
    if (ref.current) obs.observe(ref.current);
    return () => obs.disconnect();
  }, []);
  return { ref, width: w };
}

export default function MatrixPage() {
  const [names, setNames] = useState<string[]>([]);
  const [matrix, setMatrix] = useState<number[][]>([]);
  const { ref, width } = useContainerSize();

  useEffect(() => {
    (async () => {
      try {
        const r = await getSimilarityMatrix();
        setNames(r.docs);
        setMatrix(r.matrix);
      } catch {}
    })();
  }, []);

  const n = names.length;
  const longest = Math.max(0, ...names.map(nm => nm.length));
  const headerW = Math.max(140, Math.min(260, longest * 7)); // px, responsive-ish
  const gutter = 24;
  const innerW = Math.max(300, width - gutter - headerW);
  const cell = n ? Math.max(24, Math.min(72, Math.floor(innerW / n))) : 48;
  const tableH = `calc(100vh - 120px)`;

  return (
    <>
      <header className="header">
        <div className="brand">Matrix distribution</div>
        <div className="actions" style={{ gap:8 }}>
          <Link className="btn" to="/analysis">Back to analysis</Link>
          <Link className="btn" to="/">Back to workspace</Link>
        </div>
      </header>

      <div ref={ref} style={{ padding:16 }}>
        {!n ? (
          <div className="small">Upload at least two PDFs.</div>
        ) : (
          <div style={{ border:'1px solid var(--border)', borderRadius:12, overflow:'auto', height:tableH, background:'#fff', boxShadow:'var(--shadow)' }}>
            {/* header row */}
            <div style={{
              display:'grid',
              gridTemplateColumns: `${headerW}px repeat(${n}, ${cell}px)`,
              position:'sticky', top:0, background:'#fff', borderBottom:'1px solid var(--border)'
            }}>
              <div style={{ padding:10 }}></div>
              {names.map((nm, j) => (
                <div key={j} style={{ padding:10, whiteSpace:'nowrap', overflow:'hidden', textOverflow:'ellipsis', borderLeft:'1px solid var(--border)' }}>{nm}</div>
              ))}
            </div>

            {/* rows */}
            {names.map((row, i) => (
              <div key={i} style={{
                display:'grid',
                gridTemplateColumns: `${headerW}px repeat(${n}, ${cell}px)`,
                borderTop:'1px solid var(--border)'
              }}>
                <div style={{ padding:10, whiteSpace:'nowrap', overflow:'hidden', textOverflow:'ellipsis', fontWeight:600 }}>{row}</div>
                {names.map((_, j) => {
                  const v = matrix[i]?.[j] ?? 0;
                  const bg = `rgba(37,99,235, ${v})`;
                  const showText = cell >= 40;
                  return (
                    <div key={j}
                      title={(v*100).toFixed(1)+'%'}
                      style={{
                        display:'grid', placeItems:'center',
                        width:cell, height:cell, borderLeft:'1px solid var(--border)',
                        background:bg
                      }}>
                      {showText ? <span style={{ color:'#fff', textShadow:'0 1px 1px rgba(0,0,0,.4)' }}>{(v*100).toFixed(0)}%</span> : null}
                    </div>
                  );
                })}
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
