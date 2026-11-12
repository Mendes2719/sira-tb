// Dados do modelo que nao mudam enquanto a API esta no ar: os campos do
// formulario (/campos) e as metricas e cortes das faixas (/saude).
// Sao buscados uma vez e guardados aqui, para as telas nao repetirem o pedido.

import { useEffect, useState } from "react";
import { api, type Campos, type Saude } from "./api";

function usarUmaVez<T>(carregar: () => Promise<T>) {
  let promessa: Promise<T> | null = null;
  return function useDado(): T | null {
    const [dado, setDado] = useState<T | null>(null);
    useEffect(() => {
      promessa ??= carregar();
      promessa.then(setDado).catch(() => {
        promessa = null; // deixa tentar de novo na proxima tela
      });
    }, []);
    return dado;
  };
}

export const useCampos = usarUmaVez<Campos>(api.campos);
export const useSaude = usarUmaVez<Saude>(api.saude);
