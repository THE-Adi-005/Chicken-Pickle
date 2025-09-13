import React from 'react';

interface Props {
  names: string[];
  matrix: number[][];
  onPickPair?: (i: number, j: number) => void;
}

export default function SimilarityMatrix({ names, matrix, onPickPair }: Props) {
  if (!names?.length) return null;

  return (
    <div style={{ overflow: 'auto', border: '1px solid var(--border)', borderRadius: 12, background: '#fff', boxShadow: 'var(--shadow)' }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', minWidth: 560, fontSize: 12 }}>
        <thead>
          <tr>
            <th style={{ padding: 10, textAlign: 'left', position: 'sticky', top: 0, background: '#fff', borderBottom: '1px solid var(--border)' }}></th>
            {names.map((nm, j) => (
              <th key={j} style={{ padding: 10, textAlign: 'left', whiteSpace: 'nowrap', borderBottom: '1px solid var(--border)' }}>
                {nm}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {names.map((row, i) => (
            <tr key={i}>
              <td style={{ padding: 10, whiteSpace: 'nowrap', borderTop: '1px solid var(--border)', fontWeight: 600 }}>{row}</td>
              {names.map((_, j) => {
                const v = matrix[i]?.[j] ?? 0;
                const bg = `linear-gradient(90deg, rgba(37,99,235,${v}), rgba(37,99,235,${v}))`;
                return (
                  <td
                    key={j}
                    title={(v * 100).toFixed(1) + '%'}
                    onClick={() => onPickPair && onPickPair(i, j)}
                    style={{
                      padding: 10,
                      textAlign: 'center',
                      cursor: i !== j ? 'pointer' : 'default',
                      borderTop: '1px solid var(--border)',
                      borderLeft: '1px solid var(--border)',
                      background: v ? bg : 'transparent',
                      color: '#111827',
                      minWidth: 64,
                    }}
                  >
                    {(v * 100).toFixed(0)}%
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
