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

function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <div className="min-h-screen bg-slate-50">
          <TopNav />
          <main className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/explorar" element={<Explorar />} />
              <Route path="/practica/:id" element={<Detalle />} />
              <Route path="/guardadas" element={<Guardadas />} />
              <Route path="/comparar" element={<Comparar />} />
              <Route path="/postulaciones" element={<Postulaciones />} />
              <Route path="/perfil" element={<Perfil />} />
              <Route path="/admin" element={<Admin />} />
            </Routes>
          </main>
          <footer className="border-t border-slate-200 bg-white py-8">
            <div className="mx-auto max-w-7xl px-4 text-sm text-slate-500 sm:px-6 lg:px-8">
              UniPrácticas AI · Portal experimental de prácticas profesionales para Ingeniería en Informática
            </div>
          </footer>
          <Toaster position="top-right" />
        </div>
      </AppProvider>
    </BrowserRouter>
  );
}

export default App;
