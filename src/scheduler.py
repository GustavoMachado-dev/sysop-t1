"""
scheduler.py — Escalonador EDF (Earliest Deadline First) preemptivo.

Modelo de tarefas:
  - Tarefas periódicas e independentes
  - di = Pi  (deadline coincide com o período)
  - Ci conhecido e constante (WCET)
  - Troca de contexto com custo zero

Estados possíveis: READY, RUNNING, BLOCKED, FINISHED

A cada unidade de tempo o escalonador:
  1. Ativa tarefas que chegaram (arrival_time == t)
  2. Desbloqueia tarefas cujo blocked_until <= t
  3. Reativa periodicamente tarefas que completaram seu Ci
  4. Seleciona a tarefa READY com menor deadline absoluto
  5. Executa uma instrução via VM
  6. Detecta deadline miss
"""

import heapq
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple

from process import Process, ProcessState
from vm import VM, StepResult


@dataclass
class ScheduleEntry:
    """Representa um slot de escalonamento no diagrama de Gantt."""
    time: int
    process_name: Optional[str]   # None = CPU idle
    event: str = ""               # descrição do evento (preemption, block, deadline miss…)


@dataclass
class SimulationLog:
    """Resultado completo da simulação."""
    schedule: List[ScheduleEntry] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)          # saídas de SYSCALL 1/2
    deadline_misses: List[Tuple[str, int]] = field(default_factory=list)  # (nome, t)
    events: List[str] = field(default_factory=list)           # log geral de eventos


class Scheduler:
    """
    Escalonador EDF preemptivo.

    Uso:
        sched = Scheduler(processes, max_time=50)
        log = sched.run()
    """

    def __init__(self, processes: List[Process], max_time: int = 100):
        self.processes: List[Process] = processes
        self.max_time = max_time
        self.vm = VM()
        self.sch_pol: int = 1   # variável exigida pelo enunciado

        # Fila de prontos: heap por (deadline, nome) para desempate determinístico
        self._ready_heap: List[Tuple[int, str, Process]] = []
        self._running: Optional[Process] = None

        self.log = SimulationLog()

    # ------------------------------------------------------------------ #
    # Interface pública
    # ------------------------------------------------------------------ #
    def run(self) -> SimulationLog:
        """Executa a simulação até max_time ou até todos os processos terminarem."""
        for t in range(self.max_time):
            self._tick(t)
            if self._all_finished():
                self.log.events.append(f"t={t+1}: Todos os processos finalizaram.")
                break
        return self.log

    # ------------------------------------------------------------------ #
    # Loop de simulação
    # ------------------------------------------------------------------ #
    def _tick(self, t: int):
        # 1. Ativa processos que chegam neste instante
        self._activate_arrivals(t)

        # 2. Desbloqueia processos cujo tempo de bloqueio expirou
        self._unblock_processes(t)

        # 3. Detecta deadline miss ANTES de escalonar
        self._check_deadline_misses(t)

        # 4. Seleciona processo para rodar (EDF)
        candidate = self._pick_next()

        # 4a. Preempção: se o candidato é diferente do atual em execução
        if self._running and candidate and candidate != self._running:
            # Preempta o atual
            preempted = self._running
            if preempted.state == ProcessState.RUNNING:
                preempted.state = ProcessState.READY
                self._push_ready(preempted)
            self.log.events.append(
                f"t={t}: PREEMPÇÃO — '{preempted.name}' preemptado por '{candidate.name}'"
            )
            self._running = None

        # 4b. Se não há candidato, CPU ociosa
        if not candidate and not self._running:
            self.log.schedule.append(ScheduleEntry(time=t, process_name=None, event="idle"))
            return

        # 5. Executa instrução do processo selecionado
        proc = self._running if self._running else candidate
        if proc and proc.state != ProcessState.RUNNING:
            proc.state = ProcessState.RUNNING
            self._running = proc

        if not self._running:
            self.log.schedule.append(ScheduleEntry(time=t, process_name=None, event="idle"))
            return

        proc = self._running
        result = self.vm.step(proc, current_time=t)
        proc.remaining_time -= 1
        proc.executed_cycles += 1

        # Log de saída (SYSCALL 1/2)
        if result.output:
            self.log.outputs.append(f"t={t}: {result.output}")

        event_str = ""

        # 6. Trata resultado da instrução
        if result.result == StepResult.FINISHED:
            event_str = "SYSCALL_0 (fim do programa)"
            proc.state = ProcessState.FINISHED
            self._running = None
            self.log.events.append(f"t={t}: '{proc.name}' finalizou (SYSCALL 0).")

        elif result.result == StepResult.BLOCKED:
            event_str = f"BLOCKED até t={proc.blocked_until}"
            self._running = None
            self.log.events.append(
                f"t={t}: '{proc.name}' bloqueado por {result.block_duration} ut "
                f"(até t={proc.blocked_until})."
            )

        elif result.result == StepResult.OK:
            # Verifica se esgotou o Ci no período atual
            if proc.remaining_time <= 0:
                event_str = "fim do Ci"
                # Verifica se já passou o deadline (será detectado no próximo tick)
                proc.state = ProcessState.READY
                proc.activate_next_period(t + 1)
                self._push_ready(proc)
                self._running = None
                self.log.events.append(
                    f"t={t}: '{proc.name}' completou Ci, reativado para próximo período "
                    f"(próximo deadline={proc.absolute_deadline})."
                )
            # Caso contrário, continua rodando no próximo tick

        elif result.result == StepResult.PC_ERROR:
            event_str = "PC_ERROR"
            self.log.events.append(f"t={t}: ERRO de PC em '{proc.name}': {result.output}")
            proc.state = ProcessState.FINISHED
            self._running = None

        self.log.schedule.append(
            ScheduleEntry(time=t, process_name=proc.name, event=event_str)
        )

    # ------------------------------------------------------------------ #
    # Gerenciamento da fila de prontos (heap EDF)
    # ------------------------------------------------------------------ #
    def _push_ready(self, proc: Process):
        """Insere processo na fila de prontos (heap por deadline)."""
        # Usa (deadline, nome) para desempate determinístico
        heapq.heappush(self._ready_heap, (proc.absolute_deadline, proc.name, proc))

    def _pick_next(self) -> Optional[Process]:
        """Retira da heap o processo READY com menor deadline."""
        # Limpa entradas obsoletas (processos que mudaram de estado)
        while self._ready_heap:
            _, _, proc = self._ready_heap[0]
            if proc.state == ProcessState.READY:
                heapq.heappop(self._ready_heap)
                return proc
            else:
                heapq.heappop(self._ready_heap)
        return None

    # ------------------------------------------------------------------ #
    # Ativação e desbloqueio
    # ------------------------------------------------------------------ #
    def _activate_arrivals(self, t: int):
        for proc in self.processes:
            if proc.arrival_time == t and proc.state == ProcessState.READY:
                self._push_ready(proc)
                self.log.events.append(
                    f"t={t}: '{proc.name}' ativado (deadline={proc.absolute_deadline}, "
                    f"Ci={proc.computation_time}, Pi={proc.period})."
                )

    def _unblock_processes(self, t: int):
        for proc in self.processes:
            if proc.state == ProcessState.BLOCKED and proc.blocked_until <= t:
                # Recalcula deadline para o novo período após desbloqueio
                proc.activate_next_period(t)
                self._push_ready(proc)
                self.log.events.append(
                    f"t={t}: '{proc.name}' desbloqueado, novo deadline={proc.absolute_deadline}."
                )

    # ------------------------------------------------------------------ #
    # Detecção de deadline miss
    # ------------------------------------------------------------------ #
    def _check_deadline_misses(self, t: int):
        for proc in self.processes:
            if proc.state in (ProcessState.READY, ProcessState.RUNNING, ProcessState.BLOCKED):
                if t > proc.absolute_deadline and proc.remaining_time > 0:
                    miss_msg = (
                        f"t={t}: *** DEADLINE MISS *** Processo '{proc.name}' "
                        f"perdeu deadline={proc.absolute_deadline}!"
                    )
                    # Evita registrar o mesmo miss múltiplas vezes
                    key = (proc.name, proc.absolute_deadline)
                    if key not in [(n, d) for n, d in self.log.deadline_misses]:
                        self.log.deadline_misses.append((proc.name, t))
                        self.log.events.append(miss_msg)

    # ------------------------------------------------------------------ #
    def _all_finished(self) -> bool:
        return all(p.state == ProcessState.FINISHED for p in self.processes)
