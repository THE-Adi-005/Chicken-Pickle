import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import Uploader from './components/Uploader';
import DocList from './components/DocList';
import Viewer from './components/Viewer';
import RightPane from './components/RightPane';

import type { DocItem } from './components/Uploader';
import { API, deleteDoc } from './api';

export default function App() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [sel, setSel] = useState<DocItem | null>(null);
  const [goto, setGoto] = useState<number | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const r = await fetch(`${API}/api/docs`);
        const j = await r.json();
        setDocs(j.docs || []);
        if (!sel && (j.docs || []).length) setSel(j.docs[0]);
      } catch {}
    })();
  }, []);

  function handleUploaded(list: DocItem[]) {
    setDocs(list);
    if (!list.length) { setSel(null); return; }
    const keep = sel && list.find(x => x.name === sel.name);
    setSel(keep || list[0]);
  }

  async function handleDelete(name: string) {
    if (!confirm(`Delete "${name}"?`)) return;
    try {
      const r = await deleteDoc(name);
      const list = r.docs as DocItem[];
      setDocs(list);
      if (sel && sel.name === name) {
        setSel(list[0] ?? null);
      }
    } catch (e:any) {
      alert(e.message || 'Delete failed');
    }
  }

  function handleJump(targetDocName: string, page: number) {
    const t = docs.find(d => d.name === targetDocName);
    if (t) {
      setSel(t);
      setGoto(page);
      setTimeout(() => setGoto(null), 50);
    }
  }

  return (
    <>
      <header className="header">
        <div className="brand">PDF Cohort Similarity</div>
        <div className="actions">
          <Link className="btn" to="/analysis">Show analysis</Link>
          <Link className="btn" to="/analysis/matrix">Show matrix distribution</Link>
          <div
                onClick={() => window.open("http://localhost:8080", "_blank")}
                className="btn"
              >Plagiarism checker</div>

        </div>
      </header>

      <div className="layout">
        <aside className="panel" style={{ position:'relative' }}>
          <div style={{ position:'sticky', top:0, background:'#fff', zIndex:1, paddingBottom:8 }}>
            <h3 className="section-title">Workspace</h3>
            <div className="label" style={{ marginBottom:6 }}>Upload PDFs</div>
            <Uploader onUploaded={handleUploaded} />
          </div>
          <DocList
            docs={docs}
            selectedId={sel?.id ?? null}
            onSelect={setSel}
            onDelete={handleDelete}
          />
        </aside>

        <main className="main">
          <Viewer doc={sel} gotoPage={goto} />
        </main>

        <section className="panel right">
          <RightPane doc={sel} docs={docs} onJump={handleJump} />
        </section>
      </div>
    </>
  );
}
