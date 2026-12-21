"""Exercise the actual Biodome callback with and without a valid spawned unit."""
from pathlib import Path
from textwrap import dedent
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]
source = (root / 'Assets/Python/CvEventManager.py').read_text(encoding='latin1')
start = source.index('\tdef onCityDoTurn(')
end = source.index("\n\t'''", start)
handler = dedent(source[start:end])


def check(unit, active_player, turn, animals):
    calls = []
    city = SimpleNamespace(getID=lambda: 7, getX=lambda: 12, getY=lambda: 19)
    def roll(count, label):
        calls.append(('roll', count, label))
        return 0
    def spawn(*args):
        calls.append(('spawn', args))
        return unit
    player = SimpleNamespace(initUnit=spawn)
    env = {
        'GAME': SimpleNamespace(getGameTurn=lambda: turn, getActivePlayer=lambda: active_player,
                                getSorenRandNum=roll),
        'GC': SimpleNamespace(getPlayer=lambda owner: player),
        'CvUtil': SimpleNamespace(sendMessage=lambda *args: calls.append(('message', args))),
        'TRNSLTR': SimpleNamespace(getText=lambda *args: args),
        'UnitAITypes': SimpleNamespace(NO_UNITAI=-1),
        'DirectionTypes': SimpleNamespace(NO_DIRECTION=-1),
        'ColorTypes': int,
    }
    owner = 0
    state = SimpleNamespace(bNetworkMP=True, iGameSpeedPercent=100, aBiodomeList=animals,
                            aWonderTuple=(['BIODOME'], [], [], [7], [owner]))
    exec(handler, env)
    env['onCityDoTurn'](state, (city, owner))
    return calls


animal = SimpleNamespace(getName=lambda: 'Tiger', getButton=lambda: 'tiger.dds')
expected = [('roll', 1, 'Which Animal'), ('spawn', (13, 12, 19, -1, -1))]
assert check(None, 0, 10, [13]) == expected
assert check(None, 1, 10, [13]) == expected
assert check(animal, 1, 10, [13]) == expected
assert check(animal, 0, 10, [13]) == expected + [
    ('message', (('TXT_KEY_MSG_BIODOME', ('Tiger',)), 0, 16, 'tiger.dds', 11, 12, 19, True, True))]
assert check(animal, 0, 11, [13]) == []
assert check(animal, 0, 10, []) == []
print('PASS actual Biodome callback: full unit table, successful spawn, active player, unchanged RNG and cooldown')
