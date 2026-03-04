# Análise de salto de patinação artística (Python)

Aplicação em **Streamlit** para:
- calibrar duas câmeras com padrão **chessboard**,
- extrair pose com **MediaPipe** a partir de um salto (candidato) e de um salto de referência,
- reconstruir pontos 3D por triangulação estéreo com correção de distorção,
- comparar sequência candidato vs referência com alinhamento DTW,
- exibir gráficos e vídeo lado a lado.

## Requisitos

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Executar

```bash
streamlit run app.py
```

## Fluxo de uso

1. Faça upload dos vídeos do movimento candidato (câmera esquerda e direita).
2. Faça upload dos vídeos do movimento de referência (câmera esquerda e direita).
3. Envie várias imagens de calibração do chessboard para cada câmera.
4. Ajuste parâmetros do chessboard, pares mínimos válidos e visibilidade mínima.
5. Rode o processamento e verifique score, gráfico temporal e vídeos comparativos.

## Melhorias de robustez implementadas

- Validação de número mínimo de pares válidos para calibração estéreo.
- Triangulação com pontos normalizados (`undistortPoints`) para maior consistência geométrica.
- Filtro de landmarks por visibilidade mínima no MediaPipe.
- DTW com backtracking completo e validação de sinais de entrada.
- Mensagens de erro amigáveis na interface para falhas de dados/calibração.

## Observações

- O pipeline usa o mesmo conjunto de calibração para candidato e referência.
- A qualidade da calibração impacta diretamente a triangulação 3D.
- Ajuste o `landmark_id` e o eixo (`x/y/z`) para comparar diferentes partes do corpo.
