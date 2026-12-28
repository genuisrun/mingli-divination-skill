"""复用发布版的运算函数。训练数据、只读资源和生成结果分开存放。"""
from lib.core import *
from lib.core import DATA as ASSETS

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
