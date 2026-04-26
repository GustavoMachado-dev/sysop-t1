"""
parser.py — Parser da linguagem assembly hipotética descrita no TP1.

Suporta:
  .code / .endcode
  .data  / .enddata
  Labels (nome:)
  Mnemônicos: ADD SUB MULT DIV LOAD STORE BRANY BRPOS BRZERO BRNEG SYSCALL
  Modo imediato: operando precedido de '#'
  Modo direto  : operando sem '#'
  Comentários  : tudo após '#' que não seja operando (linha inteira ou inline)
               — usamos a convenção de que '#' no *início* de um token é imediato;
                 em qualquer outra posição na linha, é comentário.
"""

import re
from typing import List, Tuple, Dict
from process import Instruction, Process


# ------------------------------------------------------------------ #
# Mnemônicos válidos e quantos operandos esperam
# ------------------------------------------------------------------ #
ARITH_OPS   = {"ADD", "SUB", "MULT", "DIV"}
MEM_OPS     = {"LOAD", "STORE"}
BRANCH_OPS  = {"BRANY", "BRPOS", "BRZERO", "BRNEG"}
SYSTEM_OPS  = {"SYSCALL"}

ONE_OPERAND = ARITH_OPS | MEM_OPS | BRANCH_OPS | SYSTEM_OPS


class ParseError(Exception):
    pass


def _strip_comment(line: str) -> str:
    """
    Remove comentários inline, preservando operandos em modo imediato (#valor).

    Regras:
      - Um token '#texto' onde 'texto' é não-vazio = operando imediato → PRESERVAR
      - Um token '#' sozinho = início de comentário → REMOVER tudo a partir daí
      - Tokens posteriores ao operando que comecem com '#' sem valor = comentários
    """
    tokens = line.strip().split()
    result = []
    for tok in tokens:
        if tok == "#":
            break  # comentário puro
        # Se começa com # e tem conteúdo após, é operando imediato — preserva
        # (pode aparecer em qualquer posição como 2.º token após mnemônico ou após label)
        result.append(tok)
    return " ".join(result)


def parse_file(filepath: str) -> Tuple[List[Instruction], Dict[str, int]]:
    """
    Lê um arquivo .asm e retorna (instructions, data_section).
    instructions: lista de Instruction
    data_section: dict {nome_variavel: valor_inicial}
    """
    with open(filepath, "r", encoding="utf-8") as f:
        raw_lines = f.readlines()

    return parse_source(raw_lines)


def parse_source(lines: List[str]) -> Tuple[List[Instruction], Dict[str, int]]:
    """Parseia uma lista de strings (linhas) e retorna (instructions, data)."""
    in_code = False
    in_data = False
    instructions: List[Instruction] = []
    data: Dict[str, int] = {}
    label_map: Dict[str, int] = {}

    for lineno, raw in enumerate(lines, start=1):
        # Remove comentários e whitespace
        line = _strip_comment(raw)
        line = line.strip()
        if not line:
            continue

        upper = line.upper()

        # Diretivas de seção
        if upper == ".CODE":
            in_code = True
            in_data = False
            continue
        if upper == ".ENDCODE":
            in_code = False
            continue
        if upper == ".DATA":
            in_data = True
            in_code = False
            continue
        if upper == ".ENDDATA":
            in_data = False
            continue

        # ---- Seção de dados ------------------------------------------ #
        if in_data:
            parts = line.split()
            if len(parts) != 2:
                raise ParseError(
                    f"Linha {lineno}: declaração de variável inválida → '{line}'"
                )
            var_name = parts[0]
            try:
                value = int(parts[1])
            except ValueError:
                raise ParseError(
                    f"Linha {lineno}: valor de variável não é inteiro → '{parts[1]}'"
                )
            data[var_name] = value
            continue

        # ---- Seção de código ------------------------------------------ #
        if in_code:
            tokens = line.split()
            label = None
            idx = 0

            # Verifica se o primeiro token é uma label (termina com ':')
            if tokens[0].endswith(":"):
                label = tokens[0][:-1]   # remove o ':'
                idx = 1
                if not label:
                    raise ParseError(f"Linha {lineno}: label vazia.")

            if idx >= len(tokens):
                raise ParseError(f"Linha {lineno}: label sem instrução → '{line}'")

            mnemonic = tokens[idx].upper()
            idx += 1

            # Valida mnemônico
            all_ops = ARITH_OPS | MEM_OPS | BRANCH_OPS | SYSTEM_OPS
            if mnemonic not in all_ops:
                raise ParseError(
                    f"Linha {lineno}: mnemônico desconhecido → '{mnemonic}'"
                )

            operand = None
            immediate = False

            if mnemonic in ONE_OPERAND:
                # Recolhe tokens restantes (ignorando comentários inline que comecem com #
                # MAS apenas se o token já foi identificado como mnemônico — o operando
                # com # é modo imediato, não comentário)
                remaining = tokens[idx:]
                # Filtra tokens que são comentários puros (# sem valor junto)
                remaining = [t for t in remaining if t != "#"]
                if not remaining:
                    raise ParseError(
                        f"Linha {lineno}: '{mnemonic}' exige um operando."
                    )
                raw_op = remaining[0]
                if raw_op.startswith("#"):
                    immediate = True
                    raw_op = raw_op[1:]   # remove o '#'
                operand = raw_op

            instr = Instruction(
                mnemonic=mnemonic,
                operand=operand,
                immediate=immediate,
                label=label,
            )
            # Registra label → índice desta instrução
            if label:
                label_map[label] = len(instructions)

            instructions.append(instr)
            continue

        # Linha fora de seção conhecida — ignora (pode ser comentário ou linha em branco)

    return instructions, data, label_map


def build_process(
    name: str,
    filepath: str,
    arrival_time: int,
    period: int,
    computation_time: int,
) -> Process:
    """
    Faz o parse de um arquivo .asm e constrói um objeto Process pronto para
    ser escalonado.
    """
    instructions, data, label_map = parse_file(filepath)
    proc = Process(
        name=name,
        instructions=instructions,
        data=data,
        label_map=label_map,
        arrival_time=arrival_time,
        period=period,
        computation_time=computation_time,
    )
    return proc


def build_process_from_source(
    name: str,
    source: str,
    arrival_time: int,
    period: int,
    computation_time: int,
) -> Process:
    """
    Constrói um Process a partir de uma string de código-fonte (útil para testes).
    """
    instructions, data, label_map = parse_source(source.splitlines())
    proc = Process(
        name=name,
        instructions=instructions,
        data=data,
        label_map=label_map,
        arrival_time=arrival_time,
        period=period,
        computation_time=computation_time,
    )
    return proc
