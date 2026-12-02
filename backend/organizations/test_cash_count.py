import pytest
from .cash_count import count_cash, reconcile, MAX_CASH

def test_count_notes_and_coins_separately():
    counts,total=count_cash({"note_10000":50,"note_500":2,"coin_500":3,"coin_250":1})
    assert total==502750
    assert counts["note_500"]==2 and counts["coin_500"]==3
    assert counts["coin_1"]==0

def test_zero_cash():
    counts,total=count_cash({})
    assert total==0 and all(v==0 for v in counts.values())

@pytest.mark.parametrize("counts",[
    {"note_3000":1},{"note_10000":-1},{"coin_100":True},
    {"coin_100":1.5},{"coin_100":"2"},{"note_10000":1000000000},
    {"note_10000":999999999}, [], None,
])
def test_invalid_counts(counts):
    with pytest.raises(ValueError):count_cash(counts)

@pytest.mark.parametrize("expected,difference,status",[
    (10000,0,"balanced"),(12000,-2000,"shortage"),(8000,2000,"surplus"),
])
def test_reconciliation(expected,difference,status):
    result=reconcile(expected,{"note_10000":1})
    assert result["actual"]==10000 and result["difference"]==difference
    assert result["status"]==status

@pytest.mark.parametrize("expected",[-1,True,MAX_CASH+1])
def test_invalid_expected(expected):
    with pytest.raises(ValueError):reconcile(expected,{})
