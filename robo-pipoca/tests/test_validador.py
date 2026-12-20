import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validar_comando import (  # noqa: E402
    ComandoInvalido,
    carregar_regras,
    separar_resposta,
    validar_comando,
)

REGRAS = carregar_regras()


@pytest.mark.parametrize(
    "cmd",
    [
        "/summon wolf",
        "/summon cat ~2 ~ ~2",
        "/give @s diamond_sword",
        "/give @s cake 3",
        "/weather rain",
        "/time set night",
        "/effect @s jump_boost 30 2",
        "/effect @s clear",
        "/tp @s ~ ~20 ~",
        "/fill ~2 ~-1 ~2 ~7 ~3 ~7 oak_planks hollow",
        "/setblock ~1 ~ ~1 cake",
        "/gamemode creative",
        "/gamemode survival @s",
    ],
)
def test_comandos_permitidos(cmd):
    assert validar_comando(cmd, REGRAS) == cmd


@pytest.mark.parametrize(
    "cmd",
    [
        "/kill @e",
        "/summon creeper",
        "/summon tnt",
        "/give @a diamond 64",
        "/give @s tnt",
        "/give @s diamond 999",
        "/tp @s 0 64 0",
        "/tp @s ~ ~500 ~",
        "/fill ~ ~ ~ ~30 ~30 ~30 stone",
        "/fill ~ ~ ~ ~2 ~2 ~2 lava",
        "/setblock ~ ~ ~ tnt",
        "/op @s",
        "/effect @s wither 10",
        "/effect @s speed 9999",
        "/gamemode spectator",
        "summon wolf",
        "/",
    ],
)
def test_comandos_recusados(cmd):
    with pytest.raises(ComandoInvalido):
        validar_comando(cmd, REGRAS)


def test_separar_resposta():
    r = separar_resposta(
        "Lá vem o lobinho! <mc>/summon wolf</mc>\n<mc>/summon creeper</mc> Au au!",
        REGRAS,
    )
    assert r.fala == "Lá vem o lobinho! Au au!"
    assert r.comandos == ["/summon wolf"]
    assert len(r.recusados) == 1


def test_limite_por_resposta():
    texto = "<mc>/summon pig</mc>" * 12
    r = separar_resposta(texto, REGRAS)
    assert len(r.comandos) == REGRAS["max_por_resposta"]
    assert len(r.recusados) == 12 - REGRAS["max_por_resposta"]
