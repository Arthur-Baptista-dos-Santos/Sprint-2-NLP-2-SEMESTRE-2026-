# Guia de Diagnóstico — Plataforma IMS Forzy (Bombas BBA-001 e BBA-002)

Documento consolidado a partir da configuração e do texto de sistema da plataforma IMS Forzy
(repositório FORZY-PRINCIPAL: README.md e assistant.js). Registra parâmetros de operação do
protótipo. Não substitui a norma técnica nem o manual do fabricante.

## 1. Ativos Monitorados

A plataforma monitora um conjunto de bomba centrífuga em dois pontos de medição: BBA-001
(eixo 1) e BBA-002 (eixo 2). Cada ponto fornece velocidade de vibração (mm/s), aceleração (g) e
temperatura (°C). Fabricante WEG, tensão de 380 V e grau de proteção IP55.

## 2. Limites de Vibração Configurados na Plataforma

A plataforma aplica as faixas de velocidade RMS que ela associa à ISO 10816 para motores
menores que 15 kW:

- Normal: velocidade abaixo de 1,8 mm/s. Operação normal.
- Alerta: velocidade entre 1,8 e 4,5 mm/s. Monitorar e planejar manutenção.
- Alarme: velocidade acima de 4,5 mm/s. Parada imediata recomendada.

Estes limites valem apenas para BBA-001 e BBA-002. Não se aplicam ao motor MT-042, cujo manual
define outras faixas.

## 3. Limites de Temperatura e Tratamento de Alarmes

- Atenção (prioridade P2): temperatura igual ou superior a 35 °C.
- Crítico (prioridade P1): temperatura igual ou superior a 42 °C.
- Histerese de 10%: o alarme só é limpo quando o valor fica abaixo de 90% do limiar.

Temperatura crescente indica possível sobrecarga ou falta de lubrificação: verificar carga e
lubrificação.

## 4. Vibração por Harmônica da Rotação

- Vibração alta em 1x a rotação: provável desbalanceamento do rotor. Solução: balanceamento
  dinâmico.
- Vibração alta em 2x a rotação: provável desalinhamento de acoplamento. Solução: realinhamento
  a laser.
- Vibração alta em 3x a rotação ou mais: provável folga mecânica. Solução: inspeção de mancais e
  fixações.

## 5. Rolamento, Cavitação e Falhas Combinadas

- Vibração aleatória de alta frequência: provável defeito em rolamento. Solução: substituir o
  rolamento.
- Ruído com vibração e cavitação: sucção insuficiente ou NPSH baixo. Solução: aumentar a pressão
  de sucção.
- Vibração alta combinada com temperatura alta: possível defeito múltiplo. Solução: parada
  imediata para inspeção.
