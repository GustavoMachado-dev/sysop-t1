# TP1 — Simulador EDF com Assembly Hipotético
**Sistemas Operacionais — PUCRS / Escola Politécnica**

## Estrutura do projeto

```
tp1_so/
├── src/
│   ├── main.py        # ponto de entrada
│   ├── parser.py      # parser da linguagem assembly
│   ├── vm.py          # máquina virtual (execução instrução a instrução)
│   ├── process.py     # modelo de processo (contexto, estado, parâmetros EDF)
│   ├── scheduler.py   # escalonador EDF preemptivo
│   └── display.py     # exibição (Gantt ASCII, log de eventos)
├── programs/
│   ├── prog1.asm      # exemplo do enunciado
│   ├── prog2.asm      # programa com loop e STORE
│   └── prog3.asm      # programa com MULT e SYSCALL 1
├── tests.py           # testes unitários (sem dependências externas)
├── config.json        # exemplo de configuração JSON
└── requirements.txt
```

## Requisitos

- Python 3.8 ou superior
- Sem dependências externas (usa apenas stdlib)

## Execução

### Modo demo (3 processos embutidos)
```bash
cd src
python main.py --demo
```

### Modo interativo (menu)
```bash
cd src
python main.py
```

### Modo arquivo de configuração JSON
```bash
cd src
python main.py --config ../config.json
```

### Salvar relatório em arquivo
```bash
cd src
python main.py --demo --output relatorio.txt
```

### Testes unitários
```bash
python tests.py
```

## Formato dos arquivos .asm

```asm
.code
LOAD variavel       # modo direto: carrega valor da variável
ponto1: SUB #1      # modo imediato: subtrai constante 1; define label "ponto1"
SYSCALL 1           # imprime acc (bloqueia 1-3 ut)
BRPOS ponto1        # salta se acc > 0
SYSCALL 0           # finaliza o processo
.endcode
.data
variavel 3          # declara variável com valor inicial 3
.enddata
```

## Formato do config.json

```json
{
  "max_time": 60,
  "tasks": [
    {
      "name": "T1",
      "file": "programs/prog1.asm",
      "arrival_time": 0,
      "period": 20,
      "computation_time": 6
    }
  ]
}
```

## Política de escalonamento

- `sch_pol = 1` → EDF (Earliest Deadline First)
- Preemptivo: processo com deadline menor sempre toma a CPU
- `di = Pi` (deadline coincide com período)
- Tarefas periódicas: ao completar `Ci`, reativa no próximo período
- SYSCALL 1/2 bloqueia o processo por 1–3 unidades de tempo (aleatório)
- Deadline miss: reportado com nome da tarefa e instante de tempo
