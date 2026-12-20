"""Valida comandos de Minecraft Bedrock gerados pela IA.

A regra é simples: só passa o que estiver em minecraft/comandos_permitidos.json.
Seletores só podem ser @s (o próprio jogador) e coordenadas só relativas (~).
O mesmo conjunto de regras será reimplementado no app Android.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGRAS_PADRAO = RAIZ / "minecraft" / "comandos_permitidos.json"

_RE_MC = re.compile(r"<mc>(.*?)</mc>", re.DOTALL)
_RE_REL = re.compile(r"^~(-?\d+)?$")


def carregar_regras(caminho: Path = REGRAS_PADRAO) -> dict:
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


class ComandoInvalido(ValueError):
    pass


def _rel(valor: str) -> int:
    """Converte '~', '~5', '~-3' em deslocamento inteiro. Recusa absolutos."""
    m = _RE_REL.match(valor)
    if not m:
        raise ComandoInvalido(f"coordenada precisa ser relativa (~): {valor!r}")
    return int(m.group(1) or 0)


def _ponto(args: list[str], limite: int) -> tuple[int, int, int]:
    if len(args) != 3:
        raise ComandoInvalido("posição precisa de 3 coordenadas")
    p = tuple(_rel(a) for a in args)
    if any(abs(c) > limite for c in p):
        raise ComandoInvalido(f"posição longe demais (máx {limite})")
    return p  # type: ignore[return-value]


def _inteiro(valor: str, minimo: int, maximo: int, nome: str) -> int:
    try:
        n = int(valor)
    except ValueError as e:
        raise ComandoInvalido(f"{nome} precisa ser número: {valor!r}") from e
    if not minimo <= n <= maximo:
        raise ComandoInvalido(f"{nome} fora do limite {minimo}..{maximo}: {n}")
    return n


def _seletor(valor: str) -> None:
    if valor != "@s":
        raise ComandoInvalido(f"só o seletor @s é permitido, veio {valor!r}")


def validar_comando(comando: str, regras: dict) -> str:
    """Devolve o comando normalizado ou levanta ComandoInvalido."""
    comando = comando.strip()
    if not comando.startswith("/"):
        raise ComandoInvalido("comando precisa começar com /")
    partes = comando[1:].split()
    if not partes:
        raise ComandoInvalido("comando vazio")
    verbo, args = partes[0].lower(), partes[1:]

    if verbo == "summon":
        if not args:
            raise ComandoInvalido("summon sem mob")
        if args[0] not in regras["summon"]["mobs"]:
            raise ComandoInvalido(f"mob não permitido: {args[0]}")
        if len(args) > 1:
            _ponto(args[1:], regras["fill"]["max_distancia"])
    elif verbo == "give":
        if len(args) not in (2, 3):
            raise ComandoInvalido("give precisa de: @s item [quantidade]")
        _seletor(args[0])
        if args[1] not in regras["give"]["itens"]:
            raise ComandoInvalido(f"item não permitido: {args[1]}")
        if len(args) == 3:
            _inteiro(args[2], 1, regras["give"]["max_quantidade"], "quantidade")
    elif verbo == "weather":
        if len(args) != 1 or args[0] not in regras["weather"]:
            raise ComandoInvalido(f"clima não permitido: {args}")
    elif verbo == "time":
        if len(args) != 2 or args[0] != "set" or args[1] not in regras["time_set"]:
            raise ComandoInvalido(f"time não permitido: {args}")
    elif verbo == "effect":
        if len(args) < 2:
            raise ComandoInvalido("effect precisa de: @s efeito [segundos] [nível]")
        _seletor(args[0])
        if args[1] == "clear" and len(args) == 2:
            pass
        else:
            ef = regras["effect"]
            if args[1] not in ef["efeitos"]:
                raise ComandoInvalido(f"efeito não permitido: {args[1]}")
            if len(args) > 4:
                raise ComandoInvalido("effect com argumentos demais")
            if len(args) >= 3:
                _inteiro(args[2], 1, ef["max_segundos"], "segundos")
            if len(args) == 4:
                _inteiro(args[3], 0, ef["max_nivel"], "nível")
    elif verbo == "tp":
        if len(args) != 4:
            raise ComandoInvalido("tp precisa de: @s ~x ~y ~z")
        _seletor(args[0])
        _ponto(args[1:], regras["tp"]["max_distancia"])
    elif verbo == "fill":
        if len(args) not in (7, 8):
            raise ComandoInvalido("fill precisa de: x1 y1 z1 x2 y2 z2 bloco [modo]")
        lim = regras["fill"]["max_distancia"]
        a, b = _ponto(args[0:3], lim), _ponto(args[3:6], lim)
        volume = 1
        for i in range(3):
            volume *= abs(a[i] - b[i]) + 1
        if volume > regras["fill"]["max_volume"]:
            raise ComandoInvalido(f"fill grande demais: {volume} blocos")
        if args[6] not in regras["blocos"]:
            raise ComandoInvalido(f"bloco não permitido: {args[6]}")
        if len(args) == 8 and args[7] not in ("hollow", "outline", "keep", "replace"):
            raise ComandoInvalido(f"modo de fill não permitido: {args[7]}")
    elif verbo == "setblock":
        if len(args) != 4:
            raise ComandoInvalido("setblock precisa de: ~x ~y ~z bloco")
        _ponto(args[0:3], regras["setblock"]["max_distancia"])
        if args[3] not in regras["blocos"]:
            raise ComandoInvalido(f"bloco não permitido: {args[3]}")
    elif verbo == "gamemode":
        if len(args) not in (1, 2) or args[0] not in regras["gamemode"]:
            raise ComandoInvalido(f"gamemode não permitido: {args}")
        if len(args) == 2:
            _seletor(args[1])
    else:
        raise ComandoInvalido(f"comando não permitido: /{verbo}")

    return "/" + " ".join([verbo] + args)


@dataclass
class RespostaSeparada:
    fala: str
    comandos: list[str] = field(default_factory=list)
    recusados: list[tuple[str, str]] = field(default_factory=list)


def separar_resposta(texto: str, regras: dict) -> RespostaSeparada:
    """Separa o que a IA fala do que ela manda executar no jogo."""
    brutos = [c.strip() for c in _RE_MC.findall(texto)]
    fala = " ".join(_RE_MC.sub(" ", texto).split())
    r = RespostaSeparada(fala=fala)
    for c in brutos:
        if len(r.comandos) >= regras["max_por_resposta"]:
            r.recusados.append((c, "comandos demais numa resposta"))
            continue
        try:
            r.comandos.append(validar_comando(c, regras))
        except ComandoInvalido as e:
            r.recusados.append((c, str(e)))
    return r
