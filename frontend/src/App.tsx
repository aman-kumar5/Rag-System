import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from './components/Layout';
import { ChatPage } from './pages/ChatPage';
import { UploadPage } from './pages/UploadPage';
import { RiskDashboardPage } from './pages/RiskDashboardPage';
import { SimulatorPage } from './pages/SimulatorPage';
import { AboutPage } from './pages/AboutPage';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<ChatPage />} />
          <Route path="chat" element={<ChatPage />} />
          <Route path="upload" element={<UploadPage />} />
          <Route path="risk/:documentId" element={<RiskDashboardPage />} />
          <Route path="simulator" element={<SimulatorPage />} />
          <Route path="simulator/:documentId" element={<SimulatorPage />} />
          <Route path="about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/chat" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
