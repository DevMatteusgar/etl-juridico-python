import { BrowserRouter, Route, Routes } from "react-router-dom";
import { ToastProvider } from "./components/Toast.jsx";
import Home from "./pages/Home.jsx";
import Processos from "./pages/Processos.jsx";
import ProcessoDetalhe from "./pages/ProcessoDetalhe.jsx";
import Auditoria from "./pages/Auditoria.jsx";
import Falhas from "./pages/Falhas.jsx";
import "./styles.css";

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/processos" element={<Processos />} />
          <Route path="/processos/:numero" element={<ProcessoDetalhe />} />
          <Route path="/auditoria" element={<Auditoria />} />
          <Route path="/falhas" element={<Falhas />} />
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
}
