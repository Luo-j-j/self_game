"""机制注册表。新模块可实现 reset、tick、on_attack、snapshot。"""
from rules.loot import CrateRule

def make_features(no_crates=False):
    return [] if no_crates else [CrateRule()]
