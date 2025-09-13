import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import App from './App';
import AnalysisPage from './pages/AnalysisPage';
import MatrixPage from './pages/MatrixPage';      // NEW
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<App />} />
      <Route path="/analysis" element={<AnalysisPage />} />
      <Route path="/analysis/matrix" element={<MatrixPage />} /> {/* NEW */}
    </Routes>
  </BrowserRouter>
);


