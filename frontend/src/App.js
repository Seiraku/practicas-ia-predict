import { BrowserRouter, Routes, Route } from "react-router-dom";
import "@/App.css";
import { Toaster } from "@/components/ui/sonner";
import { AppProvider } from "@/context/AppContext";
import { TopNav } from "@/components/TopNav";
import Dashboard from "@/pages/Dashboard";
import Explorar from "@/pages/Explorar";
import Detalle from "@/pages/Detalle";
import Guardadas from "@/pages/Guardadas";
import Comparar from "@/pages/Comparar";
import Postulaciones from "@/pages/Postulaciones";
import Perfil from "@/pages/Perfil";
import Admin from "@/pages/Admin";
import Prueba from "@/pages/Prueba";
import Resultados from "@/pages/Resultados";

const Portal = ({ children }) => (
  <AppProvider>
    <div className="min-h-screen bg-slate-50">
      <TopNav />
      <main className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">{children}</main>
      <footer className="border-t border-slate-200 bg-white py-8">
        <div className="mx-auto max-w-7xl px-4 text-sm text-slate-500 sm:px-6 lg:px-8">
          UniPrácticas AI · Portal experimental de prácticas profesionales para Ingeniería en Informática
        </div>
      </footer>
    </div>
  </AppProvider>
);

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/prueba" element={<Prueba />} />
        <Route path="/resultados" element={<Resultados />} />
        <Route path="/" element={<Portal><Dashboard /></Portal>} />
        <Route path="/explorar" element={<Portal><Explorar /></Portal>} />
        <Route path="/practica/:id" element={<Portal><Detalle /></Portal>} />
        <Route path="/guardadas" element={<Portal><Guardadas /></Portal>} />
        <Route path="/comparar" element={<Portal><Comparar /></Portal>} />
        <Route path="/postulaciones" element={<Portal><Postulaciones /></Portal>} />
        <Route path="/perfil" element={<Portal><Perfil /></Portal>} />
        <Route path="/admin" element={<Portal><Admin /></Portal>} />
      </Routes>
      <Toaster position="top-right" />
    </BrowserRouter>
  );
}

export default App;
