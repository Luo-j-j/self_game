"""机制注册表。新模块可实现 reset、tick、on_attack、snapshot。"""
from rules.loot import CrateRule
from rules.regen import RegenRule

def make_features(no_crates=False):
    # --no-crates 只关闭箱子示例，生命回复默认常开。
    return [RegenRule()] if no_crates else [CrateRule(), RegenRule()]
