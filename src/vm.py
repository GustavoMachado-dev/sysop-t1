"""
vm.py — Máquina Virtual para execução das instruções assembly hipotéticas.

Executa UMA instrução por chamada de `step()`, retornando um ExecutionResult
que informa ao escalonador o que aconteceu (normal, bloqueio, fim do programa).
"""

import random
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional

from process import Process, ProcessState


class StepResult(Enum):
    OK        = "OK"         # instrução executou normalmente
    BLOCKED   = "BLOCKED"    # SYSCALL 1 ou 2 → processo vai para BLOCKED
    FINISHED  = "FINISHED"   # SYSCALL 0 → processo terminou
    PC_ERROR  = "PC_ERROR"   # PC fora dos limites (não deveria ocorrer em programas válidos)


@dataclass
class ExecutionResult:
    result: StepResult
    output: Optional[str] = None      # texto gerado por SYSCALL 1
    input_request: bool = False        # True se SYSCALL 2 (leitura)
    block_duration: int = 0            # 1..3 unidades de tempo para bloqueio


class VMError(Exception):
    pass


class VM:
    """
    Executa instruções de um Process.
    Stateless: não guarda estado próprio; opera sobre o objeto Process.
    """

    def step(self, proc: Process, current_time: int, user_input: Optional[int] = None) -> ExecutionResult:
        """
        Executa a instrução apontada por proc.pc.

        Parâmetros
        ----------
        proc         : processo em estado RUNNING
        current_time : tempo atual da simulação (para logs)
        user_input   : valor inteiro fornecido para SYSCALL 2 (se disponível)

        Retorna ExecutionResult descrevendo o efeito da instrução.
        """
        if proc.pc < 0 or proc.pc >= len(proc.instructions):
            return ExecutionResult(result=StepResult.PC_ERROR,
                                   output=f"[VM] PC={proc.pc} fora dos limites em '{proc.name}'")

        instr = proc.instructions[proc.pc]
        mnemonic = instr.mnemonic

        # ------------------------------------------------------------------ #
        # Resolve operando (valor numérico ou referência a variável)
        # ------------------------------------------------------------------ #
        def resolve(operand: str, immediate: bool) -> int:
            if immediate:
                try:
                    return int(operand)
                except ValueError:
                    raise VMError(f"Operando imediato inválido: '{operand}'")
            else:
                if operand not in proc.data:
                    raise VMError(
                        f"Variável '{operand}' não declarada na área de dados de '{proc.name}'"
                    )
                return proc.data[operand]

        # ------------------------------------------------------------------ #
        # Aritmético
        # ------------------------------------------------------------------ #
        if mnemonic == "ADD":
            proc.acc += resolve(instr.operand, instr.immediate)
            proc.pc += 1

        elif mnemonic == "SUB":
            proc.acc -= resolve(instr.operand, instr.immediate)
            proc.pc += 1

        elif mnemonic == "MULT":
            proc.acc *= resolve(instr.operand, instr.immediate)
            proc.pc += 1

        elif mnemonic == "DIV":
            divisor = resolve(instr.operand, instr.immediate)
            if divisor == 0:
                raise VMError(f"Divisão por zero em '{proc.name}' (pc={proc.pc})")
            proc.acc = int(proc.acc / divisor)   # divisão inteira com sinal
            proc.pc += 1

        # ------------------------------------------------------------------ #
        # Memória
        # ------------------------------------------------------------------ #
        elif mnemonic == "LOAD":
            proc.acc = resolve(instr.operand, instr.immediate)
            proc.pc += 1

        elif mnemonic == "STORE":
            # STORE suporta apenas modo direto
            if instr.immediate:
                raise VMError(f"STORE não suporta modo imediato (pc={proc.pc})")
            if instr.operand not in proc.data:
                raise VMError(f"Variável '{instr.operand}' não declarada.")
            proc.data[instr.operand] = proc.acc
            proc.pc += 1

        # ------------------------------------------------------------------ #
        # Saltos
        # ------------------------------------------------------------------ #
        elif mnemonic == "BRANY":
            target = self._resolve_label(proc, instr.operand)
            proc.pc = target

        elif mnemonic == "BRPOS":
            if proc.acc > 0:
                proc.pc = self._resolve_label(proc, instr.operand)
            else:
                proc.pc += 1

        elif mnemonic == "BRZERO":
            if proc.acc == 0:
                proc.pc = self._resolve_label(proc, instr.operand)
            else:
                proc.pc += 1

        elif mnemonic == "BRNEG":
            if proc.acc < 0:
                proc.pc = self._resolve_label(proc, instr.operand)
            else:
                proc.pc += 1

        # ------------------------------------------------------------------ #
        # Sistema
        # ------------------------------------------------------------------ #
        elif mnemonic == "SYSCALL":
            index = int(instr.operand)

            if index == 0:
                # HALT
                proc.state = ProcessState.FINISHED
                proc.pc += 1
                return ExecutionResult(result=StepResult.FINISHED)

            elif index == 1:
                # Impressão — bloqueia
                duration = random.randint(1, 3)
                output_str = f"[SYSCALL 1] Processo '{proc.name}' imprime: acc={proc.acc}"
                proc.pc += 1
                proc.state = ProcessState.BLOCKED
                proc.blocked_until = current_time + duration
                return ExecutionResult(
                    result=StepResult.BLOCKED,
                    output=output_str,
                    block_duration=duration,
                )

            elif index == 2:
                # Leitura — bloqueia
                duration = random.randint(1, 3)
                if user_input is not None:
                    proc.acc = user_input
                    output_str = f"[SYSCALL 2] Processo '{proc.name}' leu: {user_input}"
                else:
                    # modo simulado: lê 0
                    proc.acc = 0
                    output_str = f"[SYSCALL 2] Processo '{proc.name}' leu: 0 (simulado)"
                proc.pc += 1
                proc.state = ProcessState.BLOCKED
                proc.blocked_until = current_time + duration
                return ExecutionResult(
                    result=StepResult.BLOCKED,
                    output=output_str,
                    input_request=True,
                    block_duration=duration,
                )

            else:
                raise VMError(f"SYSCALL index desconhecido: {index}")

        else:
            raise VMError(f"Mnemônico não tratado pela VM: '{mnemonic}'")

        return ExecutionResult(result=StepResult.OK)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _resolve_label(proc: Process, label: str) -> int:
        if label not in proc.label_map:
            raise VMError(
                f"Label '{label}' não encontrada no processo '{proc.name}'"
            )
        return proc.label_map[label]
