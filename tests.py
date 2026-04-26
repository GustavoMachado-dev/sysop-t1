"""
tests.py — Testes unitários para o simulador EDF.
Execute com: python tests.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from parser import build_process_from_source, ParseError
from vm import VM, StepResult
from process import ProcessState
from scheduler import Scheduler

PASS = "✓"
FAIL = "✗"
_results = []

def test(name, fn):
    try:
        fn()
        print(f"  {PASS} {name}")
        _results.append(True)
    except Exception as e:
        print(f"  {FAIL} {name}: {e}")
        _results.append(False)


# ------------------------------------------------------------------ #
# Parser
# ------------------------------------------------------------------ #
def test_parser_basic():
    src = """
.code
LOAD val
ADD #5
STORE val
SYSCALL 0
.endcode
.data
val 10
.enddata
"""
    proc = build_process_from_source("P1", src, 0, 10, 4)
    assert len(proc.instructions) == 4, f"Esperava 4 instruções, obteve {len(proc.instructions)}"
    assert proc.data["val"] == 10
    assert proc.instructions[0].mnemonic == "LOAD"
    assert proc.instructions[1].mnemonic == "ADD"
    assert proc.instructions[1].immediate is True
    assert proc.instructions[1].operand == "5"


def test_parser_labels():
    src = """
.code
LOAD x
loop: SUB #1
BRPOS loop
SYSCALL 0
.endcode
.data
x 5
.enddata
"""
    proc = build_process_from_source("P2", src, 0, 10, 4)
    assert "loop" in proc.label_map
    assert proc.label_map["loop"] == 1  # segunda instrução (índice 1)


def test_parser_negative_immediate():
    src = """
.code
LOAD #-7
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("P3", src, 0, 10, 2)
    assert proc.instructions[0].immediate is True
    assert proc.instructions[0].operand == "-7"


# ------------------------------------------------------------------ #
# VM
# ------------------------------------------------------------------ #
def test_vm_arithmetic():
    src = """
.code
LOAD #10
ADD #5
SUB #3
MULT #2
DIV #3
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("VM1", src, 0, 20, 6)
    vm = VM()
    proc.state = ProcessState.RUNNING
    for _ in range(5):
        vm.step(proc, 0)
    # (10+5-3)*2/3 = 12*2/3 = 24/3 = 8
    assert proc.acc == 8, f"acc={proc.acc}, esperava 8"


def test_vm_store_load():
    src = """
.code
LOAD #42
STORE result
LOAD result
SYSCALL 0
.endcode
.data
result 0
.enddata
"""
    proc = build_process_from_source("VM2", src, 0, 20, 4)
    vm = VM()
    proc.state = ProcessState.RUNNING
    vm.step(proc, 0)  # LOAD #42
    vm.step(proc, 0)  # STORE result
    vm.step(proc, 0)  # LOAD result
    assert proc.acc == 42
    assert proc.data["result"] == 42


def test_vm_branch_pos():
    src = """
.code
LOAD #3
loop: SUB #1
BRPOS loop
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("VM3", src, 0, 20, 10)
    vm = VM()
    proc.state = ProcessState.RUNNING
    for _ in range(20):
        r = vm.step(proc, 0)
        if r.result == StepResult.FINISHED:
            break
    assert proc.acc == 0


def test_vm_syscall_halt():
    src = """
.code
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("VM4", src, 0, 10, 1)
    vm = VM()
    proc.state = ProcessState.RUNNING
    result = vm.step(proc, 0)
    assert result.result == StepResult.FINISHED


def test_vm_syscall_print_blocks():
    src = """
.code
LOAD #99
SYSCALL 1
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("VM5", src, 0, 20, 3)
    vm = VM()
    proc.state = ProcessState.RUNNING
    vm.step(proc, 0)       # LOAD
    result = vm.step(proc, 5)  # SYSCALL 1 at t=5
    assert result.result == StepResult.BLOCKED
    assert proc.state == ProcessState.BLOCKED
    assert 1 <= result.block_duration <= 3
    assert proc.blocked_until == 5 + result.block_duration


# ------------------------------------------------------------------ #
# Escalonador EDF
# ------------------------------------------------------------------ #
def test_scheduler_single_task():
    src = """
.code
LOAD #1
ADD #1
SYSCALL 0
.endcode
.data
.enddata
"""
    proc = build_process_from_source("S1", src, 0, 20, 3)
    sched = Scheduler([proc], max_time=30)
    log = sched.run()
    # Deve ter escalonado S1
    names = [e.process_name for e in log.schedule if e.process_name]
    assert "S1" in names


def test_scheduler_edf_ordering():
    """
    T_curto (Pi=5) deve ter prioridade sobre T_longo (Pi=20)
    pois seu deadline absoluto é menor.
    """
    src_short = """
.code
LOAD #1
SYSCALL 0
.endcode
.data
.enddata
"""
    src_long = """
.code
LOAD #2
SYSCALL 0
.endcode
.data
.enddata
"""
    t_short = build_process_from_source("T_curto", src_short, 0, 5, 2)
    t_long  = build_process_from_source("T_longo",  src_long,  0, 20, 2)
    sched = Scheduler([t_long, t_short], max_time=25)
    log = sched.run()
    # Primeira entrada deve ser T_curto (deadline=5 < deadline=20)
    first = next((e.process_name for e in log.schedule if e.process_name), None)
    assert first == "T_curto", f"Esperava T_curto primeiro, obteve {first}"


def test_scheduler_no_deadline_miss():
    """Conjunto escalonável: não deve haver deadline miss."""
    src = """
.code
ADD #1
SYSCALL 0
.endcode
.data
.enddata
"""
    t1 = build_process_from_source("A", src, 0, 10, 2)
    t2 = build_process_from_source("B", src, 0, 10, 2)
    sched = Scheduler([t1, t2], max_time=20)
    log = sched.run()
    assert len(log.deadline_misses) == 0, f"Deadline misses inesperados: {log.deadline_misses}"


# ------------------------------------------------------------------ #
# Runner
# ------------------------------------------------------------------ #
if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  TESTES UNITÁRIOS — Simulador EDF")
    print("=" * 50)

    print("\n[Parser]")
    test("parse básico (instruções + dados)", test_parser_basic)
    test("labels mapeadas corretamente", test_parser_labels)
    test("operando imediato negativo", test_parser_negative_immediate)

    print("\n[VM]")
    test("operações aritméticas encadeadas", test_vm_arithmetic)
    test("STORE e LOAD de variável", test_vm_store_load)
    test("BRPOS (loop de contagem)", test_vm_branch_pos)
    test("SYSCALL 0 finaliza processo", test_vm_syscall_halt)
    test("SYSCALL 1 bloqueia processo", test_vm_syscall_print_blocks)

    print("\n[Escalonador EDF]")
    test("tarefa única escalonada", test_scheduler_single_task)
    test("ordenação EDF (menor deadline primeiro)", test_scheduler_edf_ordering)
    test("conjunto escalonável sem deadline miss", test_scheduler_no_deadline_miss)

    passed = sum(_results)
    total = len(_results)
    print(f"\n{'=' * 50}")
    print(f"  Resultado: {passed}/{total} testes passaram")
    print("=" * 50)
    sys.exit(0 if passed == total else 1)
