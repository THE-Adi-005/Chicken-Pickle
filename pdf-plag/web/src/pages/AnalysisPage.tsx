import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import SimilarityGraph from '../components/SimilarityGraph';
import { getSimilarityMatrix } from '../api';

export default function AnalysisPage() {
  const [names, setNames] = useState<string[]>([]);
  const [matrix, setMatrix] = useState<number[][]>([]);
  const [minEdge, setMinEdge] = useState(0.2); // 20%
  const [topK, setTopK] = useState<number | undefined>(undefined);

  useEffect(() => {
    (async () => {
      try {
        const r = await getSimilarityMatrix();
        setNames(r.docs);
        setMatrix(r.matrix);
      } catch {}
    })();
  }, []);

  return (
    <>
      <header className="header">
        <div className="brand">Similarity analysis</div>
        <div className="actions" style={{ gap:8 }}>
          <Link className="btn" to="/analysis/matrix">Show matrix distribution</Link>
          <Link className="btn" to="/">Back to workspace</Link>
        </div>
      </header>

      <div style={{ padding:16, display:'grid', gap:16 }}>
        <div style={{ display:'flex', gap:12, flexWrap:'wrap' }}>
          <label className="small">Min edge: {(minEdge*100).toFixed(0)}%</label>
          <input type="range" min={0} max={100} value={minEdge*100}
            onChange={(e)=> setMinEdge(Number(e.target.value)/100)} />
          <label className="small">Top-K per node:</label>
          <select className="select" style={{ width:120 }} value={String(topK ?? '')}
            onChange={(e)=> setTopK(e.target.value ? Number(e.target.value) : undefined)}>
            <option value="">Auto</option>
            <option value="2">2</option><option value="3">3</option>
            <option value="4">4</option><option value="5">5</option>
          </select>
        </div>

        <SimilarityGraph names={names} matrix={matrix} minEdge={minEdge} topK={topK} />
      </div>
    </>
  );
}
