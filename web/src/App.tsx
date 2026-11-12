// Rotas do aplicativo. So /login e aberto; o resto passa por <Protegida>.

import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, Protegida } from "./auth";
import { Layout } from "./componentes/Layout";
import { Caso } from "./paginas/Caso";
import { Fila } from "./paginas/Fila";
import { Login } from "./paginas/Login";
import { Modelo } from "./paginas/Modelo";
import { NovoCaso } from "./paginas/NovoCaso";

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            element={
              <Protegida>
                <Layout />
              </Protegida>
            }
          >
            <Route index element={<Fila />} />
            <Route path="novo" element={<NovoCaso />} />
            <Route path="casos/:id" element={<Caso />} />
            <Route path="modelo" element={<Modelo />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
