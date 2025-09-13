import React from 'react';
import type { DocItem } from './Uploader';

interface Props {
  docs: DocItem[];
  selectedId?: number | null;
  onSelect: (d: DocItem) => void;
  onDelete: (name: string) => void;  // NEW
}

export default function DocList({ docs, selectedId, onSelect, onDelete }: Props) {
  return (
    <ul className="list">
      {docs.map((d) => (
        <li
          key={d.id}
          className={`item ${selectedId === d.id ? 'active' : ''}`}
          title={d.name}
          onClick={() => onSelect(d)}
          style={{ display:'flex', alignItems:'center', justifyContent:'space-between', gap:8 }}
        >
          <span style={{ overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{d.name}</span>
          <button
            className="icon-btn"
            title="Delete"
            onClick={(e) => { e.stopPropagation(); onDelete(d.name); }}
            aria-label={`Delete ${d.name}`}
          >
            {/* simple trash icon */}
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
              <path d="M3 6h18M9 6V4a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2m2 0-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" stroke="#ef4444" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              <path d="M10 11v6M14 11v6" stroke="#ef4444" strokeWidth="2" strokeLinecap="round"/>
            </svg>
          </button>
        </li>
      ))}
    </ul>
  );
}
