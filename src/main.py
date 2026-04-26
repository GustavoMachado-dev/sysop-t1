"""
main.py — Ponto de entrada do simulador EDF.

Uso:
    python main.py                        # modo interativo (menu)
    python main.py --config config.json   # carrega tarefas de arquivo JSON
    python main.py --demo                 # executa demo com programas embutidos

Formato do config.json:
    {
      "max_time": 50,
      "tasks": [
        {
          "name": "T1",
          "file": "programs/prog1.asm",
          "arrival_time": 0,
          "period": 10,
          "computation_time": 3
        },
        ...
      ]
    }
"""

import sys
import os
import json
import argparse

# Garante que src/ está no path quando rodado de fora
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from parser import build_process, build_process_from_source
from scheduler import Scheduler
from display import render_full_report, save_report


# ------------------------------------------------------------------ #
# Programas de demonstração embutidos
# ------------------------------------------------------------------ #
DEMO_PROGRAMS = {
    "T1": """\
.code
LOAD variable
ponto1: SUB #1
SYSCALL 1
BRPOS ponto1
SYSCALL 0
.endcode
.data
variable 3
.enddata
""",
    "T2": """\
.code
LOAD counter
loop: ADD #2
STORE counter
BRZERO done
BRANY loop
done: SYSCALL 0
.endcode
.data
counter -6
.enddata
""",
    "T3": """\
.code
LOAD val
MULT #3
STORE val
SYSCALL 1
SYSCALL 0
.endcode
.data
val 4
.enddata
""",
}

DEMO_PARAMS = [
    # (name, arrival_time, period, computation_time)
    ("T1", 0, 20, 6),
    ("T2", 2, 15, 5),
    ("T3", 0, 25, 4),
]


# ------------------------------------------------------------------ #
# Funções auxiliares
# ------------------------------------------------------------------ #
def load_from_config(config_path: str):
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    max_time = cfg.get("max_time", 100)
    processes = []
    for task in cfg["tasks"]:
        proc = build_process(
            name=task["name"],
            filepath=task["file"],
            arrival_time=task.get("arrival_time", 0),
            period=task["period"],
            computation_time=task["computation_time"],
        )
        processes.append(proc)
    return processes, max_time


def load_demo():
    processes = []
    for name, arrival, period, ci in DEMO_PARAMS:
        proc = build_process_from_source(
            name=name,
            source=DEMO_PROGRAMS[name],
            arrival_time=arrival,
            period=period,
            computation_time=ci,
        )
        processes.append(proc)
    return processes, 60


def interactive_menu():
    """Menu interativo para configurar e executar a simulação."""
    print("\n" + "=" * 60)
    print("  SIMULADOR EDF — Sistemas Operacionais / PUCRS")
    print("=" * 60)
    print("Política de escalonamento: EDF (sch_pol = 1)")
    print()

    processes = []
    print("Informe as tarefas a serem escalonadas.")
    print("Deixe o nome em branco para finalizar.\n")

    while True:
        name = input("Nome da tarefa (ou ENTER para finalizar): ").strip()
        if not name:
            break

        filepath = input(f"  Arquivo .asm de '{name}': ").strip()
        if not os.path.isfile(filepath):
            print(f"  [ERRO] Arquivo '{filepath}' não encontrado. Tarefa ignorada.")
            continue

        try:
            arrival = int(input("  Arrival time (at): "))
            period = int(input("  Período Pi (= deadline di): "))
            ci = int(input("  Computation time Ci (WCET): "))
        except ValueError:
            print("  [ERRO] Valores numéricos inválidos. Tarefa ignorada.")
            continue

        proc = build_process(
            name=name,
            filepath=filepath,
            arrival_time=arrival,
            period=period,
            computation_time=ci,
        )
        processes.append(proc)
        print(f"  ✓ Tarefa '{name}' adicionada. Memória: {proc.memory_size()} posições.\n")

    if not processes:
        print("[AVISO] Nenhuma tarefa configurada. Executando demo.")
        processes, max_time = load_demo()
    else:
        try:
            max_time = int(input("\nTempo máximo de simulação: "))
        except ValueError:
            max_time = 100

    return processes, max_time


# ------------------------------------------------------------------ #
# Main
# ------------------------------------------------------------------ #
def main():
    sch_pol = 1   # variável exigida pelo enunciado

    parser = argparse.ArgumentParser(
        description="Simulador EDF — TP1 Sistemas Operacionais PUCRS"
    )
    parser.add_argument("--config", metavar="FILE", help="Arquivo JSON de configuração")
    parser.add_argument("--demo", action="store_true", help="Executa simulação de demonstração")
    parser.add_argument("--output", metavar="FILE", help="Salva relatório em arquivo .txt")
    args = parser.parse_args()

    print(f"\nsch_pol = {sch_pol}  (EDF — Earliest Deadline First)")

    if args.demo:
        processes, max_time = load_demo()
        print("\n[DEMO] Carregados 3 processos de demonstração.")
    elif args.config:
        processes, max_time = load_from_config(args.config)
        print(f"\n[CONFIG] Carregados {len(processes)} processos de '{args.config}'.")
    else:
        processes, max_time = interactive_menu()

    if not processes:
        print("[ERRO] Nenhum processo carregado. Encerrando.")
        sys.exit(1)

    # Exibe resumo das tarefas
    print("\n" + "-" * 60)
    print(f"{'Tarefa':<10} {'at':>4} {'Pi':>6} {'Ci':>6} {'Deadline':>10} {'Memória':>8}")
    print("-" * 60)
    for p in processes:
        print(
            f"{p.name:<10} {p.arrival_time:>4} {p.period:>6} {p.computation_time:>6} "
            f"{p.absolute_deadline:>10} {p.memory_size():>8}"
        )
    print("-" * 60)
    print(f"Tempo máximo de simulação: {max_time} unidades\n")

    # Executa simulação
    sched = Scheduler(processes, max_time=max_time)
    log = sched.run()

    # Exibe resultados
    process_names = [p.name for p in processes]
    report = render_full_report(log, process_names)
    print(report)

    if args.output:
        save_report(report, args.output)


if __name__ == "__main__":
    main()
