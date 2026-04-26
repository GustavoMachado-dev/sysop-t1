"""
display.py — Exibição do escalonamento e resultados da simulação.

Oferece:
  - Diagrama de Gantt em texto (ASCII)
  - Tabela de eventos
  - Alerta de deadline miss
  - Exportação opcional para arquivo .txt
"""

from typing import List, Optional
from scheduler import SimulationLog, ScheduleEntry


# Paleta de símbolos para processos (até 10 processos)
_SYMBOLS = ["█", "▓", "░", "▒", "■", "□", "●", "○", "◆", "◇"]
_IDLE_SYM = "·"


def _get_symbol(name: str, name_list: List[str]) -> str:
    try:
        idx = name_list.index(name)
        return _SYMBOLS[idx % len(_SYMBOLS)]
    except ValueError:
        return "?"


def render_gantt(log: SimulationLog, process_names: List[str], width: int = 80) -> str:
    """Gera diagrama de Gantt em ASCII."""
    if not log.schedule:
        return "(sem dados de escalonamento)"

    lines = []
    lines.append("\n" + "=" * 60)
    lines.append("  DIAGRAMA DE GANTT")
    lines.append("=" * 60)

    # Mapa nome → símbolo
    sym_map = {name: _get_symbol(name, process_names) for name in process_names}

    # Legenda
    legend_parts = [f"{sym_map[n]}={n}" for n in process_names]
    legend_parts.append(f"{_IDLE_SYM}=idle")
    lines.append("Legenda: " + "  ".join(legend_parts))
    lines.append("")

    # Linha de tempo
    max_t = log.schedule[-1].time + 1
    entries_by_time = {e.time: e for e in log.schedule}

    chunk = width - 6
    t = 0
    while t < max_t:
        end = min(t + chunk, max_t)

        # Linha de escalonamento
        gantt_line = "CPU: |"
        for tt in range(t, end):
            entry = entries_by_time.get(tt)
            if entry is None or entry.process_name is None:
                gantt_line += _IDLE_SYM
            else:
                gantt_line += sym_map.get(entry.process_name, "?")
        gantt_line += "|"
        lines.append(gantt_line)
        lines.append("     +" + "-" * (end - t) + "+")

        # Régua: marca a cada 5 unidades com número de 2 dígitos
        ruler1 = "     |"   # dezenas
        ruler2 = "     |"   # unidades
        for tt in range(t, end):
            if tt % 5 == 0:
                s = f"{tt:02d}"
                ruler1 += s[0]
                ruler2 += s[1]
            else:
                ruler1 += " "
                ruler2 += " "
        lines.append(ruler1 + "|")
        lines.append(ruler2 + "|")
        lines.append("")
        t = end

    return "\n".join(lines)


def render_events(log: SimulationLog) -> str:
    """Lista cronológica de eventos."""
    lines = ["\n" + "=" * 60, "  LOG DE EVENTOS", "=" * 60]
    if not log.events:
        lines.append("(nenhum evento registrado)")
    for ev in log.events:
        lines.append(f"  {ev}")
    return "\n".join(lines)


def render_outputs(log: SimulationLog) -> str:
    """Saídas geradas por SYSCALL 1/2."""
    lines = ["\n" + "=" * 60, "  SAÍDAS DOS PROCESSOS (SYSCALL)", "=" * 60]
    if not log.outputs:
        lines.append("  (nenhuma saída)")
    for out in log.outputs:
        lines.append(f"  {out}")
    return "\n".join(lines)


def render_deadline_misses(log: SimulationLog) -> str:
    """Alertas de deadline miss."""
    lines = ["\n" + "=" * 60, "  DEADLINE MISSES", "=" * 60]
    if not log.deadline_misses:
        lines.append("  ✓ Nenhum deadline perdido.")
    else:
        for name, t in log.deadline_misses:
            lines.append(f"  ✗ Processo '{name}' perdeu o deadline no instante t={t}")
    return "\n".join(lines)


def render_full_report(log: SimulationLog, process_names: List[str]) -> str:
    """Relatório completo da simulação."""
    parts = [
        render_gantt(log, process_names),
        render_outputs(log),
        render_events(log),
        render_deadline_misses(log),
    ]
    return "\n".join(parts) + "\n"


def save_report(report: str, filepath: str):
    """Salva o relatório em um arquivo texto."""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nRelatório salvo em: {filepath}")
