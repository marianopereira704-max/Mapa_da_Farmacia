# Resultado da ação com vários meses depois

Decisões de 04/12/2026. Antes, cada ciclo (loja + mês do planograma) tinha um único Retrato de Vendas e um único Estoque atualizado. Reenviar um deles substituía o anterior.

## O que mudou

| Ponto | Decisão |
|---|---|
| Arquivos | Um Retrato de Vendas e um Estoque atualizado por mês, na pasta do ciclo: `retrato_vendas_2026-12.xlsx`, `estoque_atualizado_2026-12.xlsx` |
| Mês do envio | Pop-up em todo envio de Retrato ou Estoque atualizado. Vem marcado com o mês do rodapé do Retrato, e o consultor confirma ou corrige |
| Só o Estoque atualizado | Pop-up marcado no mês mais recente que tem Retrato e ainda não tem Estoque; senão, no mês seguinte ao último enviado |
| Envio separado | Os dois arquivos podem ir em envios diferentes. O mês só tem resultado quando os dois estão lá |
| Meses aceitos | Do mês do planograma (inclusive) até o mês atual, sem limite de quantidade |
| Mesmo mês de novo | Substitui, com a confirmação "Sim, substituir" de sempre |
| Período incompleto | Aceito com aviso, sem converter para mês médio. Fica marcado como "Parcial" no quadro |
| Mês do planograma | Aceito e marcado como "Mês da execução" |
| Upload | Lista "Já enviados" por mês, mostrando o que tem e o que falta |
| Conferência | Quadro "Evolução mês a mês" (Antes, Depois e Variação em R$ e %, um mês por linha) e seletor de mês com a tela completa do mês. Abre no mês completo mais recente |
| Mês faltando arquivo | Aparece no quadro e no seletor como "falta …" |
| Arquivo no mês errado | Botão "Remover este mês", com confirmação: apaga os dois arquivos do mês |
| Ciclos antigos | `retrato_vendas.xlsx`/`estoque_atualizado.xlsx` sem mês no nome valem como o mês de `retrato_vendas_periodo` no metadata.json, depois `retrato_vendas_ano_mes`, depois o mês seguinte ao planograma |

## Cálculo

O Antes é o mesmo para todos os meses: a média dos 3 meses do Estoque do mês do planograma. Cada mês usa o próprio Retrato e o próprio Estoque atualizado. O faturamento Antes pode variar um pouco de um mês para outro porque, quando o produto estava sem estoque, o preço vem do Retrato daquele mês.

## Metadata

O período de cada mês fica em `metadata.json`, em `resultado_meses: {"2026-12": {"inicio", "fim", "origem"}}`. As chaves antigas (`retrato_vendas_periodo`, `retrato_vendas_ano_mes`) não são mais gravadas: elas definem o mês dos arquivos legados, e mudá-las mudaria o mês de um arquivo que já está lá.

## Código

- `modules/meses_resultado.py`: nome dos arquivos, mês de cada um, legado, mês sugerido e período. Sem Streamlit.
- `modules/inventario.py`: guarda os arquivos de resultado de cada ciclo para a lista "Já enviados". O nome-base mais longo vence, para `estoque_atualizado_2026-12` não ser lido como `estoque`.
- `app.py`: pop-up de mês no Upload, carregamento por mês, quadro, seletor e remoção na Conferência.
- `modules/resultado_tela.py`: `evolucao_html`.
