// Marca do SIRA-TB: a imagem (pulmoes sob o arco do medidor de risco) e o
// nome ao lado.
//
// Desde 11/11 a imagem e um ARQUIVO (web/public/marca.svg e
// marca-clara.svg), e nao mais um desenho escrito aqui dentro. Foi pedido
// do Murilo: "substituir a logo por uma imagem mesmo, nao por uma figura".
// A vantagem pratica e que trocar a logo virou trocar um arquivo: qualquer
// SVG ou PNG quadrado com esses dois nomes entra sem mexer no codigo. Foi
// assim que o desenho mudou duas vezes no mesmo dia sem tocar neste arquivo.
//
// Lapide. A segunda versao (09/11) era um pulmao desenhado em SVG dentro de
// um quadradinho menta de cantos redondos. O quadradinho era o problema:
// icone dentro de um quadrado arredondado e a cara de logo de tela pronta.
// A marca nova nao tem moldura; o desenho dela esta explicado no comentario
// de marca-clara.svg.
//
// draggable={false}: imagem tem arrasto nativo, e na barra lateral ela fica
// dentro de um link. Sem isso, um clique com o mouse andando um pouco vira
// "arrastar a imagem" em vez de abrir a fila.

interface Props {
  /** em que fundo a marca vai ficar; escolhe a versao clara ou a escura */
  fundo?: "escuro" | "claro";
  tamanho?: number;
}

export function Marca({ fundo = "escuro", tamanho = 40 }: Props) {
  return (
    <>
      <img
        className="marca-imagem"
        src={fundo === "escuro" ? "/marca-clara.svg" : "/marca.svg"}
        alt=""
        width={tamanho}
        height={tamanho}
        draggable={false}
      />
      <span className="marca-nome">
        SIRA-TB
        <small>Risco de abandono</small>
      </span>
    </>
  );
}
