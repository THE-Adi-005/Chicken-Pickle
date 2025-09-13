import React from 'react';
import { API } from '../api';

export interface DocAbout {
  pct_text: number;
  pct_img: number;
  pct_diag: number;
  pct_code: number;
}

export interface DocItem {
  id: number;
  name: string;
  about: DocAbout;
}

interface Props {
  onUploaded: (docs: DocItem[]) => void;
}

export default function Uploader({ onUploaded }: Props) {
  async function onChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files;
    if (!f || !f.length) return;

    const fd = new FormData();
    Array.from(f).forEach((x) => fd.append('files', x));

    const r = await fetch(`${API}/api/docs/upload`, { method: 'POST', body: fd });
    const j = await r.json();
    onUploaded(j.docs as DocItem[]);
  }

  return (
    <div className="space-y-2">
      <label className="text-sm font-medium">Upload PDFs</label>
      <input type="file" multiple accept="application/pdf" onChange={onChange} />
    </div>
  );
}
