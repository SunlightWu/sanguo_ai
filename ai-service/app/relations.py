"""Question wording and historical expressions for person relationships."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Relation:
    name: str
    triggers: tuple[str, ...]
    expressions: tuple[str, ...]


RELATIONS = (
    Relation("friendship", ("好友", "朋友", "友人", "交友", "友善"),
             ("友善", "相善", "交好", "亲善", "好合", "欢交", "亲爱")),
    Relation("personal_conflict", ("关系不好", "不和", "不喜欢", "有仇", "仇人", "嫌隙"),
             ("不和", "不善", "有隙", "构怨", "怨恨", "深恨", "疏远", "猜忌")),
    Relation("military_conflict", ("敌人", "敌对", "交战", "对手", "与谁打仗"),
             ("仇敌", "交战", "相拒", "相攻", "攻伐", "背叛")),
    Relation("trust", ("信任", "器重", "重用", "亲信"),
             ("亲信", "器重", "倚重", "委任", "腹心", "敬信")),
    Relation("kinship", ("亲戚", "亲属", "家人", "兄弟", "父子"),
             ("父子", "兄弟", "姻亲", "宗族", "婚姻")),
)


def match_relation(question: str) -> Relation | None:
    return next((relation for relation in RELATIONS
                 if any(trigger in question for trigger in relation.triggers)), None)
