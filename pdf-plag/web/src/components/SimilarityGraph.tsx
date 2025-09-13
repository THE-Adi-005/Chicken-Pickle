import React, { useMemo } from 'react';

interface Props {
  names: string[];
  matrix: number[][];
  minEdge?: number;        // 0..1
  topK?: number;           // max strongest edges per node
}

function clamp(v:number,min:number,max:number){ return Math.max(min, Math.min(max, v)); }

export default function SimilarityGraph({ names, matrix, minEdge = 0.2, topK }: Props) {
  const n = names.length;
  if (!n) return <div className="small">Upload at least two PDFs to view the graph.</div>;

  // size scales with N
  const size = clamp(520 + n*36, 520, 1200);
  const margin = 70;
  const rOuter = (Math.min(size, 900)/2) - margin;
  const center = { x: size/2, y: size/2 };

  // choose a sensible default topK if not given
  const k = topK ?? (n > 18 ? 2 : n > 12 ? 3 : 5);

  const nodes = useMemo(() => {
    return names.map((nm, i) => {
      const a = (i / n) * Math.PI * 2 - Math.PI/2;
      return { name: nm, x: center.x + rOuter * Math.cos(a), y: center.y + rOuter * Math.sin(a) };
    });
  }, [names, n, rOuter]);

  const edges = useMemo(() => {
    // topK strongest per node
    const cand: Set<string> = new Set();
    for (let i=0;i<n;i++){
      const row = (matrix[i] || []).map((w, j)=>({ j, w })).filter(o => o.j !== i);
      row.sort((a,b)=> b.w - a.w);
      row.slice(0, k).forEach(({j,w}) => {
        if (w >= minEdge) {
          const key = i < j ? `${i}-${j}` : `${j}-${i}`;
          cand.add(key);
        }
      });
    }
    const out: {i:number;j:number;w:number}[] = [];
    cand.forEach(key => {
      const [a,b] = key.split('-').map(Number);
      const w = matrix[a]?.[b] ?? 0;
      if (w >= minEdge) out.push({ i:a, j:b, w });
    });
    out.sort((a,b)=> b.w - a.w);
    return out;
  }, [matrix, n, minEdge, k]);

  return (
    <div style={{ display:'grid', gridTemplateColumns:'1fr 260px', gap:16 }}>
      <svg width="100%" height={size} viewBox={`0 0 ${size} ${size}`} style={{ display:'block', background:'#fff', border:'1px solid var(--border)', borderRadius:12, boxShadow:'var(--shadow)' }}>
        {/* edges */}
        {edges.map((e, idx) => {
          const a = nodes[e.i], b = nodes[e.j];
          const sw = 1 + e.w * 6;
          const op = 0.2 + e.w * 0.6;
          return (
            <g key={idx}>
              <title>{`${names[e.i]} ↔ ${names[e.j]}: ${(e.w*100).toFixed(1)}%`}</title>
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#2563eb" strokeWidth={sw} strokeOpacity={op} />
            </g>
          );
        })}
        {/* nodes with numeric labels only (names in legend) */}
        {nodes.map((n, i) => (
          <g key={i} transform={`translate(${n.x},${n.y})`}>
            <circle r={16} fill="#2563eb" stroke="#1d4ed8" strokeWidth={2} />
            <text x={0} y={-24} textAnchor="middle" fontSize="12" fill="#111827">{i+1}</text>
            <title>{names[i]}</title>
          </g>
        ))}
      </svg>

      {/* legend + guidance */}
      <div style={{ alignSelf:'start' }}>
        <h3 className="section-title">Legend</h3>
        <div className="small" style={{ maxHeight: size-90, overflow:'auto', border:'1px solid var(--border)', borderRadius:8, padding:8 }}>
          {names.map((nm, i) => (
            <div key={i} style={{ display:'flex', gap:6, alignItems:'center', padding:'4px 0' }}>
              <span style={{ width:18, textAlign:'right', fontWeight:700 }}>{i+1}.</span>
              <span style={{ overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{nm}</span>
            </div>
          ))}
        </div>
        <p className="small" style={{ marginTop:8 }}>Edge thickness/opacity reflect similarity.</p>
      </div>
    </div>
  );
}
