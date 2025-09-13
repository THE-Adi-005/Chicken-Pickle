import React, { useEffect, useRef, useState } from 'react';
import { API } from '../api';
import type { DocItem } from './Uploader';

const ADOBE_KEY = import.meta.env.VITE_ADOBE_EMBED_API_KEY as string | undefined;

declare global { interface Window { AdobeDC?: any } }

interface Props {
  doc: DocItem | null;
  gotoPage?: number | null;   // NEW: ask viewer to jump
}

export default function Viewer({ doc, gotoPage = null }: Props) {
  const divRef = useRef<HTMLDivElement>(null);
  const apisRef = useRef<any>(null);
  const [url, setUrl] = useState<string>("");

  useEffect(() => {
    if (!doc) return;
    setUrl(`${API}/files/${encodeURIComponent(doc.name)}`);
  }, [doc?.name]);

  useEffect(() => {
    if (!doc || !divRef.current || !ADOBE_KEY || !window.AdobeDC) return;

    const view = new window.AdobeDC.View({
      clientId: ADOBE_KEY,
      divId: divRef.current.id,
    });

    view.previewFile(
      { content: { location: { url: `${API}/files/${encodeURIComponent(doc.name)}` } }, metaData: { fileName: doc.name } },
      { embedMode: 'SIZED_CONTAINER' }
    );
    view.getAPIs().then((apis: any) => { apisRef.current = apis; });

  }, [doc?.name]);

  useEffect(() => {
    if (!gotoPage || gotoPage < 1) return;
    // Try Adobe API first
    if (apisRef.current?.setCurrentPage) {
      apisRef.current.setCurrentPage(gotoPage);
    } else if (url) {
      // fallback: PDF Open Parameter
      setUrl(`${API}/files/${encodeURIComponent(doc?.name || '')}#page=${gotoPage}`);
    }
  }, [gotoPage]);

  if (!doc) return <em>Select a PDF</em>;

  return (
    <div className="viewer">
      {ADOBE_KEY && window.AdobeDC ? (
        <div id="adobe-view" ref={divRef} style={{ width:'100%', height:'100%' }} />
      ) : (
        <iframe title={doc.name} src={url} style={{ width:'100%', height:'100%', border:'none' }} />
      )}
    </div>
  );
}
