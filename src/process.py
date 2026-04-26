"""
process.py — Modelo de processo para a VM assembly hipotética.
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Dict, Optional


class ProcessState(Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    BLOCKED = "BLOCKED"
    FINISHED = "FINISHED"


@dataclass
class Instruction:
    """Representa uma instrução decodificada."""
    mnemonic: str
    operand: Optional[str] = None   # valor bruto (pode ser label, var, #N, N)
    immediate: bool = False          # True se operando começa com '#'
    label: Optional[str] = None      # label que esta instrução define (se houver)

    def __repr__(self):
        op = f" {'#' if self.immediate else ''}{self.operand}" if self.operand else ""
        lbl = f"{self.label}: " if self.label else ""
        return f"{lbl}{self.mnemonic}{op}"


@dataclass
class Process:
    """
    Representa um processo/tarefa na VM.

    Atributos de escalonamento EDF:
      arrival_time      : instante de chegada (ativação inicial)
      period            : período Pi (= deadline di)
      computation_time  : Ci — WCET, tempo total de CPU necessário por período
      absolute_deadline : deadline absoluto corrente = activation_time + period
      remaining_time    : tempo de CPU restante no período corrente
      blocked_until     : instante em que o bloqueio termina (SYSCALL 1/2)
      activation_time   : instante da última ativação periódica
    """
    # Identificação
    name: str

    # Programa
    instructions: List[Instruction] = field(default_factory=list)
    data: Dict[str, int] = field(default_factory=dict)
    label_map: Dict[str, int] = field(default_factory=dict)  # label -> índice instrução

    # Contexto de execução (salvo/restaurado na troca de contexto)
    pc: int = 0
    acc: int = 0

    # Snapshot dos valores iniciais da área de dados (para reset periódico)
    _initial_data: Dict[str, int] = field(default_factory=dict)

    # Estado
    state: ProcessState = ProcessState.READY

    # Parâmetros EDF
    arrival_time: int = 0
    period: int = 1
    computation_time: int = 1
    absolute_deadline: int = 0
    remaining_time: int = 0
    blocked_until: int = 0
    activation_time: int = 0

    # Histórico para exibição
    executed_cycles: int = 0   # ciclos totais de CPU consumidos (todas as ativações)

    def __post_init__(self):
        self.absolute_deadline = self.arrival_time + self.period
        self.remaining_time = self.computation_time
        self.activation_time = self.arrival_time
        # Guarda snapshot dos valores iniciais para reset a cada período
        self._initial_data = dict(self.data)

    # ------------------------------------------------------------------ #
    # Comparação para a priority_queue do EDF (menor deadline = maior prio)
    # ------------------------------------------------------------------ #
    def __lt__(self, other: "Process") -> bool:
        return self.absolute_deadline < other.absolute_deadline

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Process):
            return NotImplemented
        return self.name == other.name

    def __hash__(self):
        return hash(self.name)

    def save_context(self) -> Dict:
        return {"pc": self.pc, "acc": self.acc}

    def restore_context(self, ctx: Dict):
        self.pc = ctx["pc"]
        self.acc = ctx["acc"]

    def activate_next_period(self, current_time: int):
        """Reinicia o processo para o próximo período periódico."""
        self.activation_time = current_time
        self.absolute_deadline = current_time + self.period
        self.remaining_time = self.computation_time
        self.pc = 0
        self.acc = 0
        self.data = dict(self._initial_data)   # restaura variáveis ao estado inicial
        self.state = ProcessState.READY

    def memory_size(self) -> int:
        return len(self.instructions) + len(self.data)

    def __repr__(self):
        return (
            f"Process({self.name}, state={self.state.value}, "
            f"pc={self.pc}, acc={self.acc}, "
            f"deadline={self.absolute_deadline}, remaining={self.remaining_time})"
        )
